"""
Étape 3 : découpage en passages et vectorisation.

python -m neurolex.chunk

Lit les fichiers data/clean/*.json

Écrit trois fichiers :
- data/vectors/chunks.json   (les passages et leurs métadonnées)
- data/vectors/vectors.npy   (un vecteur par passage)
- data/vectors/config.json   (modèle et réglages utilisés)

Trois temps :
    1. Découper    : passages d'environ CHUNK_SIZE caractères, coupés entre deux phrases, avec un chevauchement
    2. Vectoriser  : un modèle d'embedding local transforme chaque passage en vecteur
    3. Sauvegarder : la ligne i de vectors.npy est le vecteur du passage i de chunks.json
"""

import json
import re
import statistics
import numpy as np

from collections import Counter
from datetime import date

from neurolex.corpus import ROOT
from neurolex.parse import CLEAN_DIR


VECTORS_DIR = ROOT / "data" / "vectors"
# Configuration retenue après la comparaison (python -m neurolex.compare, voir le rapport)
CHUNK_SIZE = 800     # taille visée d'un passage, en caractères
CHUNK_OVERLAP = 150  # nombre de caractères repris de la fin du passage précédent
MODEL_NAME = "intfloat/multilingual-e5-small"
# Ponctuations qui terminent une phrase (pour recoller une phrase coupée par un saut de page)
SENTENCE_END = (".", "!", "?", ":", ";", "»")
# Frontière entre deux phrases : une ponctuation forte, des espaces, puis une majuscule, un chiffre ou un guillemet.
# (?<=...) et (?=...) vérifient ce qui précède et ce qui suit, comme ça seuls les espaces entre les phrases sont retirées.
SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?…])\s+(?=[A-ZÀÂÇÉÈÊËÎÏÔÛÙÜŒ0-9«\"(])")


# ---------------------------------------------------------------------------
# Découpage
# ---------------------------------------------------------------------------

def split_sentences(paragraph, max_length):
    """Découpe un paragraphe en phrases."""
    # Un tableau (plusieurs lignes) est découpé par rangée, un paragraphe par phrase
    if "\n" in paragraph:
        pieces = paragraph.split("\n")
    else:
        pieces = SENTENCE_BOUNDARY.split(paragraph)

    sentences = []
    for piece in pieces:

        # Cas rare : une énumération ou une rangée de tableau très longue, sans ponctuation.
        while len(piece) > max_length:
            cut = piece.rfind(" ", 0, max_length)
            if cut <= 0:
                cut = max_length
            # On la coupe au dernier espace avant la limite.
            sentences.append(piece[:cut].strip())
            piece = piece[cut:].strip()

        if piece.strip():
            sentences.append(piece.strip())

    return sentences


def document_paragraphs(document):
    """Renvoie la liste des paragraphes d'un document."""
    # Formats sans pages : les paragraphes sont séparés par une ligne vide
    if "pages" not in document:
        paragraphs = []
        for paragraph in document["text"].split("\n\n"):
            paragraphs.append((None, paragraph))
        return paragraphs

    # Cas PDF : on parcourt les pages dans l'ordre
    paragraphs = []
    for page in document["pages"]:
        for paragraph in page["text"].split("\n\n"):

            # Le paragraphe précédent est-il une phrase inachevée que celui-ci continue ?
            if paragraphs and not paragraphs[-1][1].endswith(SENTENCE_END) and paragraph[:1].islower():
                previous_page, previous_text = paragraphs[-1]
                paragraphs[-1] = (previous_page, previous_text + " " + paragraph)
            else:
                paragraphs.append((page["page"], paragraph))
    return paragraphs


def overlap_tail(sentences, overlap):
    """
    Renvoie le début du passage suivant, repris de la fin du passage précédent.

    On reprend les dernières phrases entières qui tiennent dans `overlap` caractères.
    Si la dernière phrase est à elle seule trop longue, on reprend sa fin, coupée entre deux mots.
    """
    # Dernières phrases entières, en partant de la fin, tant qu'elles tiennent
    kept = []
    total = 0
    for sentence in reversed(sentences):
        if total + len(sentence) > overlap:
            break
        kept.insert(0, sentence)
        total += len(sentence) + 1  # +1 pour l'espace entre deux phrases

    # Si aucune phrase entière ne tient, on prend la fin de la dernière phrase
    if not kept and sentences and overlap > 0:
        end = sentences[-1][-overlap:]
        if " " in end:
            # On commence après le premier espace, pour ne pas reprendre un mot coupé
            kept = [end[end.find(" ") + 1:]]

    return kept


def split_text(paragraphs, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """
    Découpe une liste de (page, paragraphe) en passages.

    - Un passage regroupe des phrases entières jusqu'à environ `chunk_size` caractères.
    - Le passage suivant commence par la fin du précédent (`overlap` caractères).
    - Un titre "## " ferme le passage en cours : un passage ne mélange jamais deux sections, et il retient le titre de sa section.
    - Un passage retient la page de sa première phrase.
    """
    chunks = []
    section = ""
    current = []            # (page, phrase) du passage en cours
    new_sentence_count = 0  # phrases ajoutées au passage en cours, hors chevauchement

    def close_chunk():
        # Un passage fait uniquement de la reprise du précédent n'apporte rien, on l'ignore
        if new_sentence_count == 0:
            return
        first_page = current[0][0]
        sentences = []
        for _, sentence in current:
            sentences.append(sentence)
        chunks.append((first_page, section, " ".join(sentences)))

    for page, paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue

        # Titre de section
        if paragraph.startswith("## "):
            # On ferme le passage en cours et on change de section
            close_chunk()
            current = []
            new_sentence_count = 0
            section = paragraph[3:].strip()
            continue

        for sentence in split_sentences(paragraph, chunk_size):

            # Longueur actuelle du passage (+1 par phrase pour l'espace qui les sépare)
            current_length = 0
            for _, existing in current:
                current_length += len(existing) + 1

            # Le passage est plein
            if new_sentence_count > 0 and current_length + len(sentence) > chunk_size:
                # On le ferme, et le suivant commence par le chevauchement
                close_chunk()

                last_page = current[-1][0]
                previous_sentences = []
                for _, existing in current:
                    previous_sentences.append(existing)

                current = []
                for repeated in overlap_tail(previous_sentences, overlap):
                    current.append((last_page, repeated))
                new_sentence_count = 0

            current.append((page, sentence))
            new_sentence_count += 1

    close_chunk()

    # On ne garde que les passages assez longs pour avoir un sens
    meaningful_chunks = []
    for chunk in chunks:
        if len(chunk[2].split()) >= 4:
            meaningful_chunks.append(chunk)
    return meaningful_chunks


def chunk_document(document, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Découpe un document nettoyé en passages, avec les métadonnées de chaque passage."""
    paragraphs = document_paragraphs(document)
    pieces = split_text(paragraphs, chunk_size, overlap)

    chunks = []
    for number, (page, section, text) in enumerate(pieces):
        chunks.append({
            "id": f"{document['source']}-{number}",
            "source": document["source"],
            "title": document["title"],
            "publisher": document["publisher"],
            "sector": document["sector"],
            "format": document["format"],
            "url": document["url"],
            "page": page,
            "section": section,
            "text": text,
        })
    return chunks


def build_chunks(chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Découpe tous les documents de data/clean/ et renvoie la liste de tous les passages."""
    chunks = []
    for path in sorted(CLEAN_DIR.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        chunks += chunk_document(document, chunk_size, overlap)
    return chunks


# ---------------------------------------------------------------------------
# Vectorisation
# ---------------------------------------------------------------------------

def text_to_embed(chunk):
    """Texte réellement donné au modèle : titre du document et section, puis le passage."""
    header = chunk["title"]
    if chunk["section"]:
        header += f" – {chunk['section']}"
    return f"{header}\n{chunk['text']}"


def embed(model, model_name, texts, is_query=False):
    """
    Vectorise une liste de textes. Renvoie une matrice (nombre de textes x dimension).

    Les vecteurs sont normalisés (norme 1) pour réduire la similarité cosinus entre deux vecteurs
    à leur produit scalaire, plus rapide à calculer (étapes 4 et 5).
    """
    # Les modèles e5 ont été entraînés avec un préfixe "query: " pour les questions et "passage: " pour les documents.
    if "e5" in model_name:
        if is_query:
            prefix = "query: "
        else:
            prefix = "passage: "
        prefixed_texts = []
        for text in texts:
            prefixed_texts.append(prefix + text)
        texts = prefixed_texts

    # La barre de progression n'est utile que pour le corpus, pas pour quelques questions
    vectors = model.encode(texts, batch_size=32, normalize_embeddings=True, show_progress_bar=not is_query, convert_to_numpy=True)
    # float32 : deux fois moins de place que float64, et une précision suffisante
    return vectors.astype(np.float32)


def count_truncated(model, texts):
    """Nombre de textes plus longs que ce que le modèle peut lire."""
    token_ids = model.tokenizer(texts, add_special_tokens=True)["input_ids"]
    truncated = 0
    for ids in token_ids:
        # Au-delà de max_seq_length tokens, le modèle ignore la fin du texte sans prévenir
        if len(ids) > model.max_seq_length:
            truncated += 1
    return truncated


# ---------------------------------------------------------------------------
# Sauvegarde
# ---------------------------------------------------------------------------

def load_model(model_name=MODEL_NAME):
    """Charge un modèle d'embedding. Il est téléchargé au premier appel, puis lu en local."""
    # Import ici et pas en haut du fichier. SentenceTransformer est lent, et inutile pour la découpe
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(model_name)


def main():
    # Découpage et statistiques
    chunks = build_chunks()
    lengths = []
    for chunk in chunks:
        lengths.append(len(chunk["text"]))

    print(f"{len(chunks)} passages (taille visée {CHUNK_SIZE} car., chevauchement {CHUNK_OVERLAP})")
    print(f"  longueur : min {min(lengths)}, médiane {statistics.median(lengths):.0f}, max {max(lengths)}")
    print("  documents qui fournissent le plus de passages :")
    chunks_per_source = Counter(chunk["source"] for chunk in chunks)
    for source, count in chunks_per_source.most_common(5):
        print(f"    {count:>5}  {source}  ({count / len(chunks):.0%})")

    # Vectorisation
    print(f"\nVectorisation avec {MODEL_NAME}...")
    model = load_model()
    texts = []
    for chunk in chunks:
        texts.append(text_to_embed(chunk))
    vectors = embed(model, MODEL_NAME, texts)
    truncated = count_truncated(model, texts)

    # Sauvegarde des trois fichiers
    VECTORS_DIR.mkdir(parents=True, exist_ok=True)
    np.save(VECTORS_DIR / "vectors.npy", vectors)

    chunks_json = json.dumps(chunks, ensure_ascii=False, indent=1)
    (VECTORS_DIR / "chunks.json").write_text(chunks_json, encoding="utf-8")

    config = {
        "model": MODEL_NAME,
        "dimension": int(vectors.shape[1]),
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "chunk_count": len(chunks),
        "date": date.today().isoformat(),
    }
    (VECTORS_DIR / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")

    print(f"\nMatrice {vectors.shape[0]} x {vectors.shape[1]} enregistrée dans {VECTORS_DIR}")
    print(f"{truncated} passage(s) dépassent la longueur maximale du modèle ({model.max_seq_length} tokens).")


if __name__ == "__main__":
    main()
