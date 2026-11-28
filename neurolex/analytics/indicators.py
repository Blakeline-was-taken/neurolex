"""
Étape 7 : indicateurs sur le corpus.

python -m neurolex.analytics.indicators

Calcule, à partir des textes nettoyés (étape 2), des passages et des vecteurs (étape 3) :
1. La composition du corpus par format et par filière
2. Le volume de chaque document
3. La distribution de la taille des passages
4. La fréquence des mots-clés de la thématique dans chaque document, et les mots les plus fréquents du corpus
5. Une projection des vecteurs des passages en deux dimensions (ACP)

Le résultat est enregistré dans data/analytics/indicators.json.
L'API le renvoie à la route GET /analytics, et l'onglet Analyse de l'interface web en fait des graphiques.
"""

import json
import re

import numpy as np

from collections import Counter
from neurolex.common.paths import ANALYTICS_DIR, CLEAN_DIR, VECTORS_DIR


# Largeur des classes de l'histogramme des tailles de passages
SIZE_BIN_WIDTH = 50
# Nombre de caractères sous lequel un passage est compté comme "court"
SHORT_PASSAGE = 200
# Nombre de mots les plus fréquents à garder
TOP_WORD_COUNT = 30
# Longueur de l'extrait de passage affiché au survol d'un point de la projection
EXCERPT_LENGTH = 120

# Mots-clés de la thématique : un libellé, et l'expression régulière qui en reconnaît les variantes.
# \w* accepte toutes les terminaisons. "éolien" reconnaît aussi "éolienne", "éoliennes", "éoliens".
KEYWORDS = {
    "éolien": r"éolien\w*",
    "solaire / photovoltaïque": r"solaires?|photovolta\w*",
    "hydraulique": r"hydraulique\w*|hydroélectri\w*",
    "marémotrice / marin": r"marémotri\w*|énergies? marines?|hydroliennes?",
    "biomasse / bois": r"biomasse\w*|bois[- ]énergie",
    "biogaz / biométhane": r"biogaz|biométhane|méthanis\w*",
    "géothermie": r"géotherm\w*",
    "pompe à chaleur": r"pompes? à chaleur|PAC",
    "chaleur renouvelable": r"chaleur renouvelable\w*|réseaux? de chaleur",
    "hydrogène": r"hydrogène",
    "nucléaire": r"nucléaires?",
    "stockage": r"stockage",
}

# Mots vides du français (très fréquents mais sans substance). Ils sont retirés avant de compter les mots les plus fréquents.
STOPWORDS = set("""
a à au aux avec ce ces cet cette ci comme dans de des du elle elles en entre est et été être eux il ils je la le les leur
leurs lui ma mais me même mes moi mon ne nos notre nous on ou où par pas pour qu que qui sa sans se ses si son sont sur
ta te tes toi ton tu un une vos votre vous y ça ont fait faire peut peuvent doit doivent sera seront était étaient
ainsi alors aussi autre autres avant après bien car cela celle celles celui ceux chaque comment dont donc encore
entre fois hors ici jusqu leur lors moins non notamment outre par parmi plus plusieurs pourquoi puis quand quel quelle
quelles quels sous selon soit tandis tant tous tout toute toutes très trop vers via voire déjà dès afin cas ceci
avoir avait ayant sont sera être été étant deux trois quatre cinq six dix cent mille
""".split())


# ---------------------------------------------------------------------------
# Chargement des données
# ---------------------------------------------------------------------------

def load_documents():
    """Textes nettoyés de l'étape 2 (un JSON par document), triés par nom de fichier."""
    paths = sorted(CLEAN_DIR.glob("*.json"))
    if not paths:
        raise FileNotFoundError(f"aucun texte nettoyé dans {CLEAN_DIR} : lancer python -m neurolex.preprocessing.parse")

    documents = []
    for path in paths:
        documents.append(json.loads(path.read_text(encoding="utf-8")))
    return documents


def load_chunks():
    """Passages, vecteurs et configuration du découpage de l'étape 3."""
    chunks_path = VECTORS_DIR / "chunks.json"
    if not chunks_path.exists():
        raise FileNotFoundError(f"aucun passage dans {VECTORS_DIR} : lancer python -m neurolex.embedding.chunk")

    chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
    vectors = np.load(VECTORS_DIR / "vectors.npy")
    config = json.loads((VECTORS_DIR / "config.json").read_text(encoding="utf-8"))
    return chunks, vectors, config


# ---------------------------------------------------------------------------
# Composition du corpus et volume par document (1. et 2.)
# ---------------------------------------------------------------------------

def composition(documents, chunks, field):
    """
    Répartition du corpus selon un champ ("format" ou "sector").
    Pour chaque valeur, nombre de documents, de mots et de passages, de la plus grosse à la plus petite (en mots).
    """
    groups = {}
    for document in documents:
        group = groups.setdefault(document[field], {"documents": 0, "words": 0, "passages": 0})
        group["documents"] += 1
        group["words"] += document["word_count"]

    for chunk in chunks:
        groups[chunk[field]]["passages"] += 1

    rows = []
    for value, group in groups.items():
        rows.append({"name": value, **group})
    rows.sort(key=lambda row: row["words"], reverse=True)
    return rows


def document_volumes(documents, chunks):
    """Nombre de mots et de passages de chaque document, du plus gros au plus petit."""
    passages_by_source = Counter()
    for chunk in chunks:
        passages_by_source[chunk["source"]] += 1

    rows = []
    for document in documents:
        rows.append({
            "source": document["source"],
            "title": document["title"],
            "format": document["format"],
            "sector": document["sector"],
            "words": document["word_count"],
            "passages": passages_by_source[document["source"]],
        })
    rows.sort(key=lambda row: row["words"], reverse=True)
    return rows


# ---------------------------------------------------------------------------
# Taille des passages (3.)
# ---------------------------------------------------------------------------

def passage_sizes(chunks, config):
    """Histogramme de la taille des passages (en caractères), et quelques statistiques."""
    sizes = np.array([len(chunk["text"]) for chunk in chunks])

    # Classes de SIZE_BIN_WIDTH caractères, de 0 jusqu'au plus long passage
    upper = (sizes.max() // SIZE_BIN_WIDTH + 1) * SIZE_BIN_WIDTH
    edges = np.arange(0, upper + SIZE_BIN_WIDTH, SIZE_BIN_WIDTH)
    counts, _ = np.histogram(sizes, bins=edges)

    bins = []
    for i, count in enumerate(counts):
        bins.append({"start": int(edges[i]), "end": int(edges[i + 1]), "count": int(count)})

    return {
        "bins": bins,
        "chunk_size": config["chunk_size"],
        "count": int(len(sizes)),
        "min": int(sizes.min()),
        "median": int(np.median(sizes)),
        "mean": int(sizes.mean()),
        "max": int(sizes.max()),
        "short_count": int((sizes < SHORT_PASSAGE).sum()),
        "short_threshold": SHORT_PASSAGE,
    }


# ---------------------------------------------------------------------------
# Mots-clés et mots fréquents (4.)
# ---------------------------------------------------------------------------

def keyword_matrix(documents):
    """
    Nombre d'occurrences de chaque mot-clé dans chaque document.
    On donne aussi la fréquence pour 1 000 mots, pour comparer des documents de tailles très différentes.
    """
    # Les expressions sont compilées une seule fois. IGNORECASE ignore les majuscules, sauf pour "PAC" (sigle).
    patterns = {}
    for label, expression in KEYWORDS.items():
        flags = re.IGNORECASE
        if label == "pompe à chaleur":
            flags = 0
        patterns[label] = re.compile(r"\b(?:" + expression + r")\b", flags)

    rows = []
    for document in documents:
        counts = {}
        frequencies = {}
        for label, pattern in patterns.items():
            count = len(pattern.findall(document["text"]))
            counts[label] = count
            frequencies[label] = round(count / document["word_count"] * 1000, 2)

        rows.append({
            "source": document["source"],
            "title": document["title"],
            "sector": document["sector"],
            "counts": counts,
            "per_1000_words": frequencies,
        })

    # Documents regroupés par filière, pour que les lignes d'une même filière se suivent
    rows.sort(key=lambda row: (row["sector"], row["source"]))
    return {"keywords": list(KEYWORDS), "documents": rows}


def top_words(documents):
    """Mots les plus fréquents du corpus, sans les mots vides ni les nombres."""
    counter = Counter()
    for document in documents:
        # Suites de lettres (accents compris) d'au moins 3 caractères, en minuscules
        words = re.findall(r"[^\W\d_]{3,}", document["text"].lower())
        for word in words:
            if word not in STOPWORDS:
                counter[word] += 1

    rows = []
    for word, count in counter.most_common(TOP_WORD_COUNT):
        rows.append({"word": word, "count": count})
    return rows


# ---------------------------------------------------------------------------
# Projection des vecteurs (5.)
# ---------------------------------------------------------------------------

def projection(chunks, vectors):
    """
    Projection des vecteurs des passages sur deux dimensions, par analyse en composantes principales (ACP).

    L'ACP cherche les deux directions selon lesquelles les vecteurs varient le plus.
    On la calcule avec une décomposition en valeurs singulières (SVD) des vecteurs centrés.
    La part de variance expliquée indique quelle part de l'information des 384 dimensions la carte conserve.
    """
    # Centrage (on retire le vecteur moyen)
    centered = vectors - vectors.mean(axis=0)

    # SVD : les lignes de components sont les directions principales, de la plus importante à la moins importante
    _, singular_values, components = np.linalg.svd(centered, full_matrices=False)
    coordinates = centered @ components[:2].T

    # Part de la variance totale portée par chacune des deux premières directions
    variances = singular_values ** 2
    explained = variances[:2] / variances.sum()

    points = []
    for chunk, (x, y) in zip(chunks, coordinates):
        excerpt = chunk["text"][:EXCERPT_LENGTH]
        if len(chunk["text"]) > EXCERPT_LENGTH:
            excerpt += "..."
        points.append({
            "x": round(float(x), 4),
            "y": round(float(y), 4),
            "sector": chunk["sector"],
            "source": chunk["source"],
            "page": chunk.get("page"),
            "excerpt": excerpt,
        })

    return {"explained_variance": [round(float(value), 3) for value in explained], "points": points}


# ---------------------------------------------------------------------------
# Assemblage
# ---------------------------------------------------------------------------

def compute_indicators():
    """Calcule tous les indicateurs."""
    documents = load_documents()
    chunks, vectors, config = load_chunks()

    total_words = 0
    for document in documents:
        total_words += document["word_count"]

    return {
        "summary": {
            "documents": len(documents),
            "words": total_words,
            "passages": len(chunks),
            "embedding_model": config["model"],
        },
        "by_format": composition(documents, chunks, "format"),
        "by_sector": composition(documents, chunks, "sector"),
        "documents": document_volumes(documents, chunks),
        "passage_sizes": passage_sizes(chunks, config),
        "keywords": keyword_matrix(documents),
        "top_words": top_words(documents),
        "projection": projection(chunks, vectors),
    }


def main():
    indicators = compute_indicators()

    ANALYTICS_DIR.mkdir(parents=True, exist_ok=True)
    output = ANALYTICS_DIR / "indicators.json"
    output.write_text(json.dumps(indicators, ensure_ascii=False), encoding="utf-8")

    # Résumé
    summary = indicators["summary"]
    print(f"{summary['documents']} documents, {summary['words']} mots, {summary['passages']} passages\n")

    print("Par format :")
    for row in indicators["by_format"]:
        share = row["words"] / summary["words"] * 100
        print(f"  {row['name']:<6}{row['documents']:>3} documents {row['words']:>8} mots ({share:4.1f} %) {row['passages']:>6} passages")

    print("\nDocuments les plus longs :")
    for row in indicators["documents"][:5]:
        share = row["words"] / summary["words"] * 100
        print(f"  {row['words']:>7} mots ({share:4.1f} %)  {row['source']}")

    sizes = indicators["passage_sizes"]
    print(f"\nTaille des passages : médiane {sizes['median']}, moyenne {sizes['mean']}, de {sizes['min']} à {sizes['max']} caractères")
    print(f"  {sizes['short_count']} passages de moins de {sizes['short_threshold']} caractères")

    words = []
    for row in indicators["top_words"][:15]:
        words.append(row["word"])
    print(f"\nMots les plus fréquents : {', '.join(words)}")

    explained = indicators["projection"]["explained_variance"]
    print(f"\nProjection ACP : {explained[0] * 100:.1f} % + {explained[1] * 100:.1f} % de la variance")
    print(f"\nIndicateurs enregistrés dans {output}")


if __name__ == "__main__":
    main()
