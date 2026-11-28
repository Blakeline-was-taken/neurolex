"""
Tests de la détection des formats et de la validation de sources.csv (étape 1).

python -m pytest tests/test_corpus.py
"""

import io
import zipfile

from neurolex.common.sources import Source, load_sources, validate_source
from neurolex.corpus.files import detect_format


# ---------------------------------------------------------------------------
# Détection du format réel
# ---------------------------------------------------------------------------

def make_zip(names):
    """Archive zip en mémoire contenant des fichiers vides aux noms donnés."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in names:
            archive.writestr(name, "")
    return buffer.getvalue()


def test_detect_pdf():
    assert detect_format(b"%PDF-1.7\n...") == "pdf"


def test_detect_docx():
    assert detect_format(make_zip(["word/document.xml"])) == "docx"


def test_detect_other_zip():
    # Une archive zip qui n'est pas un document Word
    assert detect_format(make_zip(["data.csv"])) is None


def test_detect_html():
    assert detect_format(b"<!DOCTYPE html><html><body>Erreur 404</body></html>") == "html"


def test_detect_txt():
    assert detect_format("== Titre ==\nTexte en wikitexte.".encode("utf-8")) == "txt"


def test_detect_binary():
    assert detect_format(b"\x89PNG\r\n\x1a\n\x00\x00") is None


# ---------------------------------------------------------------------------
# sources.csv
# ---------------------------------------------------------------------------

def make_source(**changes):
    """Ligne de sources.csv valide, avec les modifications données."""
    values = {
        "filename": "rapport.pdf",
        "format": "pdf",
        "sector": "eolien",
        "title": "Rapport",
        "publisher": "Éditeur",
        "url": "https://example.org/rapport.pdf",
        "access_date": "2026-11-21",
        "license": "Licence Ouverte 2.0",
    }
    values.update(changes)
    return Source(**values)


def test_valid_source():
    assert validate_source(make_source()) == []


def test_source_unsafe_filename():
    assert validate_source(make_source(filename="../secret.pdf")) != []


def test_source_extension_mismatch():
    assert validate_source(make_source(filename="rapport.html")) != []


def test_source_http_url():
    assert validate_source(make_source(url="http://example.org/rapport.pdf")) != []


def test_source_empty_column():
    assert validate_source(make_source(license="")) != []


def test_project_sources_csv_is_valid():
    # Le vrai sources.csv du projet : lève une erreur s'il est mal formé
    sources = load_sources()
    assert len(sources) == 25
