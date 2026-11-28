"""
Tests du découpage en passages (étape 3).

python -m pytest tests/test_chunk.py

Ces tests n'utilisent pas le modèle d'embedding, seul le découpage est testé.
"""

from neurolex.embedding.chunk import chunk_document, overlap_tail, split_sentences, split_text


def make_paragraphs(text, page=None):
    """Transforme un texte en liste de (page, paragraphe), le format attendu par split_text()."""
    paragraphs = []
    for paragraph in text.split("\n\n"):
        paragraphs.append((page, paragraph))
    return paragraphs


def test_split_text_size_and_overlap():
    text = "Phrase numéro un du test. " * 60
    chunks = split_text(make_paragraphs(text), chunk_size=200, overlap=50)

    # Plusieurs passages, aucun ne dépasse la taille visée plus le chevauchement
    assert len(chunks) > 1
    for _, _, chunk in chunks:
        assert len(chunk) <= 200 + 50

    # Le passage 2 commence par la fin du passage 1
    first = chunks[0][2]
    second = chunks[1][2]
    assert first.endswith(second.split(". ")[0] + ".")


def test_split_text_cuts_between_sentences():
    text = "Première phrase assez longue pour le test. Deuxième phrase assez longue elle aussi. " * 10
    chunks = split_text(make_paragraphs(text), chunk_size=150, overlap=0)

    # Chaque passage se termine à la fin d'une phrase
    for _, _, chunk in chunks:
        assert chunk.endswith(".")


def test_split_text_section_closes_chunk():
    text = "## Éolien\n\nLe parc éolien progresse en 2024.\n\n## Solaire\n\nLe parc solaire progresse aussi en 2024."
    chunks = split_text(make_paragraphs(text), chunk_size=800, overlap=150)

    # Deux sections : deux passages, chacun avec son titre de section, sans mélange
    assert len(chunks) == 2
    assert chunks[0][1] == "Éolien"
    assert chunks[1][1] == "Solaire"
    assert "solaire" not in chunks[0][2]


def test_split_text_keeps_page():
    paragraphs = [(3, "Le parc éolien progresse en 2024 de 1,1 GW.")]
    chunks = split_text(paragraphs, chunk_size=800, overlap=150)
    assert chunks[0][0] == 3


def test_split_text_drops_tiny_chunks():
    # Un passage de moins de 4 mots n'a pas de sens, il est écarté
    chunks = split_text(make_paragraphs("Voir annexe."), chunk_size=800, overlap=150)
    assert chunks == []


def test_split_text_empty():
    assert split_text([], chunk_size=800, overlap=150) == []


def test_split_sentences_long_sentence_is_cut():
    # Une "phrase" sans ponctuation plus longue que la limite est coupée entre deux mots
    sentence = "mot " * 100
    pieces = split_sentences(sentence.strip(), 50)
    for piece in pieces:
        assert len(piece) <= 50


def test_overlap_tail_takes_whole_sentences():
    sentences = ["Phrase un.", "Phrase deux.", "Phrase trois."]
    assert overlap_tail(sentences, 30) == ["Phrase deux.", "Phrase trois."]


def test_chunk_document_metadata():
    document = {
        "source": "test.html",
        "title": "Titre",
        "publisher": "Éditeur",
        "sector": "eolien",
        "format": "html",
        "url": "https://example.org",
        "text": "Le parc éolien français atteint 23,5 GW fin 2024.",
    }
    chunks = chunk_document(document)

    assert len(chunks) == 1
    assert chunks[0]["id"] == "test.html-0"
    assert chunks[0]["sector"] == "eolien"
    assert chunks[0]["page"] is None
