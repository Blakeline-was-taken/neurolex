"""
Tests du calcul des indicateurs (étape 7).

python -m pytest tests/test_indicators.py

Les indicateurs sont calculés sur de petites données construites à la main, pas sur le corpus.
"""

import numpy as np

from neurolex.analytics.indicators import composition, keyword_matrix, passage_sizes, projection, top_words


def make_document(source, file_format, sector, text):
    return {
        "source": source,
        "title": source,
        "format": file_format,
        "sector": sector,
        "text": text,
        "word_count": len(text.split()),
    }


DOCUMENTS = [
    make_document("a.pdf", "pdf", "eolien", "Les éoliennes en mer et le parc éolien terrestre produisent de l'électricité."),
    make_document("b.html", "html", "solaire", "Le photovoltaïque et le solaire thermique progressent."),
]
CHUNKS = [
    {"source": "a.pdf", "format": "pdf", "sector": "eolien", "page": 1, "text": "x" * 120},
    {"source": "a.pdf", "format": "pdf", "sector": "eolien", "page": 2, "text": "x" * 760},
    {"source": "b.html", "format": "html", "sector": "solaire", "page": None, "text": "x" * 790},
]


def test_composition_by_format():
    rows = composition(DOCUMENTS, CHUNKS, "format")

    pdf = rows[0]
    assert pdf["name"] == "pdf"
    assert pdf["documents"] == 1
    assert pdf["passages"] == 2


def test_passage_sizes():
    sizes = passage_sizes(CHUNKS, {"chunk_size": 800})

    # Toutes les tailles sont comptées une fois, dans des classes de 50 caractères
    total = 0
    for size_bin in sizes["bins"]:
        total += size_bin["count"]
    assert total == 3
    assert sizes["median"] == 760
    assert sizes["short_count"] == 1


def test_keyword_matrix_counts_variants():
    matrix = keyword_matrix(DOCUMENTS)

    rows = {}
    for row in matrix["documents"]:
        rows[row["source"]] = row["counts"]

    # "éoliennes" et "éolien" sont deux variantes du même mot-clé
    assert rows["a.pdf"]["éolien"] == 2
    assert rows["b.html"]["solaire / photovoltaïque"] == 2
    assert rows["b.html"]["éolien"] == 0


def test_top_words_removes_stopwords():
    words = []
    for row in top_words(DOCUMENTS):
        words.append(row["word"])

    assert "les" not in words
    assert "le" not in words


def test_projection_shape():
    # 3 vecteurs de dimension 4 : 3 points, et une part de variance entre 0 et 1 pour chaque axe
    vectors = np.array([[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]])
    result = projection(CHUNKS, vectors)

    assert len(result["points"]) == 3
    for share in result["explained_variance"]:
        assert 0 <= share <= 1
