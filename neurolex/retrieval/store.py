"""
Étape 4 : base vectorielle Chroma.

Range dans une base Chroma persistante (data/chroma/) les passages produits à l'étape 3 : pour chaque passage, son identifiant,
son vecteur, son texte et ses métadonnées (source, page, section...). La base permet ensuite de retrouver les passages les plus
proches d'une question.

Utilisé par l'API (api/app.py) et par l'évaluation (retrieval/evaluate.py).
"""

import json
import numpy as np
import chromadb

from collections import Counter
from datetime import date
from neurolex.common.paths import CHROMA_DIR, VECTORS_DIR
from neurolex.embedding.chunk import embed, load_model


# Nom de la collection Chroma (équivalent d'une table) qui contient les passages
COLLECTION_NAME = "neurolex"
# Nombre de passages envoyés à Chroma en une fois (Chroma refuse les lots trop gros)
BATCH_SIZE = 1000
# Métadonnées recopiées de chunks.json dans la base, pour pouvoir citer ses sources
METADATA_FIELDS = ["source", "title", "publisher", "sector", "format", "url", "page", "section"]


class StoreNotIndexedError(Exception):
    """La base est vide : il faut d'abord indexer le corpus."""


class VectorStore:
    """
    Accès à la base vectorielle : indexation, recherche et statistiques.

    Le modèle d'embedding utilisé pour vectoriser les questions est celui qui a servi à vectoriser les passages : son nom est
    enregistré avec la collection au moment de l'indexation. Interroger la base avec un autre modèle donnerait des résultats
    absurdes, car les deux modèles ne placent pas les textes dans le même espace.
    """

    def __init__(self, path=CHROMA_DIR):
        # La base est écrite sur le disque et survit à l'arrêt du programme
        self.client = chromadb.PersistentClient(path=str(path))
        # Modèle chargé à la première recherche
        self.model = None
        self.model_name = None

    # -----------------------------------------------------------------------
    # Collection
    # -----------------------------------------------------------------------

    def collection_exists(self):
        """Indique si la collection existe déjà dans la base."""
        for collection in self.client.list_collections():
            # Selon la version de Chroma, list_collections() renvoie des noms ou des objets Collection
            if isinstance(collection, str):
                name = collection
            else:
                name = collection.name
            if name == COLLECTION_NAME:
                return True
        return False

    def get_collection(self):
        """Renvoie la collection, ou lève une StoreNotIndexedError si la base est vide."""
        if not self.collection_exists():
            raise StoreNotIndexedError("la base est vide : lancer l'indexation (POST /index)")
        return self.client.get_collection(COLLECTION_NAME)

    # -----------------------------------------------------------------------
    # Indexation
    # -----------------------------------------------------------------------

    def index(self):
        """
        Range dans la base les passages et les vecteurs de data/vectors/.

        La collection est entièrement recréée à chaque indexation : sinon, les passages d'une ancienne version du corpus
        resteraient dans la base à côté des nouveaux. Renvoie le nombre de passages indexés.
        """
        # Lecture des fichiers produits par l'étape 3
        config = json.loads((VECTORS_DIR / "config.json").read_text(encoding="utf-8"))
        chunks = json.loads((VECTORS_DIR / "chunks.json").read_text(encoding="utf-8"))
        vectors = np.load(VECTORS_DIR / "vectors.npy")

        # Les deux fichiers doivent correspondre, ligne i de vectors.npy = vecteur du passage i de chunks.json
        if len(chunks) != vectors.shape[0]:
            raise ValueError(f"{len(chunks)} passages mais {vectors.shape[0]} vecteurs : relancer python -m neurolex.embedding.chunk")

        # Suppression de l'ancienne collection, puis création d'une collection vide.
        # Les métadonnées de la collection gardent la trace de la configuration, en particulier du modèle.
        if self.collection_exists():
            self.client.delete_collection(COLLECTION_NAME)
        collection = self.client.create_collection(
            name=COLLECTION_NAME,
            metadata={
                "hnsw:space": "cosine", # demande à Chroma de comparer les vecteurs par similarité cosinus.
                "model": config["model"],
                "dimension": config["dimension"],
                "chunk_size": config["chunk_size"],
                "chunk_overlap": config["chunk_overlap"],
                "indexed_on": date.today().isoformat(),
            },
        )

        # Ajout des passages, par lots
        for start in range(0, len(chunks), BATCH_SIZE):
            batch = chunks[start:start + BATCH_SIZE]

            ids = []
            documents = []
            metadatas = []
            for chunk in batch:
                ids.append(chunk["id"])
                documents.append(chunk["text"])
                metadatas.append(to_metadata(chunk))

            collection.add(
                ids=ids,
                embeddings=vectors[start:start + BATCH_SIZE].tolist(),
                documents=documents,
                metadatas=metadatas,
            )

        return collection.count()

    # -----------------------------------------------------------------------
    # Recherche
    # -----------------------------------------------------------------------

    def load_model(self):
        """Charge le modèle d'embedding enregistré avec la collection (une seule fois)."""
        model_name = self.get_collection().metadata["model"]

        # Déjà chargé : rien à faire. Le nom peut avoir changé après une nouvelle indexation.
        if self.model is not None and self.model_name == model_name:
            return

        self.model = load_model(model_name)
        self.model_name = model_name

    def search(self, question, k=5, sector=None, source=None):
        """
        Renvoie les k passages les plus proches de la question, du plus proche au moins proche.

        `sector` et `source` permettent de restreindre la recherche à une filière ou à un document.
        Chaque résultat contient le texte du passage, son score de similarité (de -1 à 1, plus c'est haut, plus c'est proche)
        et les métadonnées nécessaires pour citer la source.
        """
        collection = self.get_collection()
        self.load_model()

        # Vectorisation de la question, avec le même modèle que les passages
        question_vector = embed(self.model, self.model_name, [question], is_query=True)[0]

        # Filtre facultatif sur les métadonnées.
        # Une condition s'écrit {"sector": "eolien"}, plusieurs se combinent avec "$and".
        conditions = []
        if sector:
            conditions.append({"sector": sector})
        if source:
            conditions.append({"source": source})
        where = None
        if len(conditions) == 1:
            where = conditions[0]
        elif len(conditions) > 1:
            where = {"$and": conditions}

        # Recherche des k plus proches voisins.
        # On demande aussi les vecteurs des passages trouvés pour calculer nous-mêmes le score (voir plus bas).
        response = collection.query(
            query_embeddings=[question_vector.tolist()],
            n_results=k,
            where=where,
            include=["documents", "metadatas", "embeddings"],
        )

        # Chroma renvoie une liste de résultats par question.
        # Comme on en pose qu'une, on ne prends que le premier résultat.
        ids = response["ids"][0]
        documents = response["documents"][0]
        metadatas = response["metadatas"][0]
        embeddings = np.asarray(response["embeddings"][0], dtype=np.float32)

        results = []
        for rank in range(len(ids)):
            metadata = metadatas[rank]

            # Score = similarité cosinus. Dans notre cas, un simple produit scalaire.
            # On le calcule ici plutôt que de convertir la "distance" de Chroma, dont la définition dépend du réglage de la base.
            score = float(np.dot(question_vector, embeddings[rank]))

            results.append({
                "rank": rank + 1,
                "id": ids[rank],
                "score": round(score, 4),
                "text": documents[rank],
                "source": metadata["source"],
                "title": metadata["title"],
                "publisher": metadata["publisher"],
                "sector": metadata["sector"],
                "format": metadata["format"],
                "url": metadata["url"],
                "page": metadata.get("page"),        # absente pour les formats sans pages
                "section": metadata.get("section", ""),
            })

        return results

    # -----------------------------------------------------------------------
    # Statistiques
    # -----------------------------------------------------------------------

    def stats(self):
        """Renvoie le contenu de la base (nombre de passages, répartition par filière et par document, configuration)."""
        collection = self.get_collection()

        # Métadonnées de tous les passages (sans les vecteurs ni les textes, inutiles ici)
        metadatas = collection.get(include=["metadatas"])["metadatas"]
        by_sector = Counter(metadata["sector"] for metadata in metadatas)
        by_source = Counter(metadata["source"] for metadata in metadatas)

        return {
            "chunk_count": collection.count(),
            "model": collection.metadata["model"],
            "dimension": collection.metadata["dimension"],
            "chunk_size": collection.metadata["chunk_size"],
            "chunk_overlap": collection.metadata["chunk_overlap"],
            "indexed_on": collection.metadata["indexed_on"],
            "by_sector": dict(by_sector.most_common()),
            "by_source": dict(by_source.most_common()),
        }


def to_metadata(chunk):
    """
    Construit les métadonnées Chroma d'un passage.

    Chroma n'accepte que des chaînes, des nombres et des booléens. Une valeur None est refusée.
    On omet donc simplement la clé dans ce cas.
    """
    metadata = {}
    for field in METADATA_FIELDS:
        if chunk[field] is not None:
            metadata[field] = chunk[field]
    return metadata
