"""
Outils communs au corpus.

Ce module est utilisé par tous les autres. Il regroupe :
- les chemins du projet
- la lecture et la validation de sources.csv
- la détection du format réel d'un fichier
- les empreintes SHA-256 et le fichier corpus.lock.json
- une extraction de texte rapide, utilisée seulement pour contrôler le corpus
- la lecture de questions.csv
"""

import csv
import hashlib
import io
import json
import re
import zipfile

from dataclasses import dataclass, fields
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


# Racine du projet : le dossier parent du package neurolex/
ROOT = Path(__file__).resolve().parent.parent
SOURCES_CSV = ROOT / "sources.csv"
QUESTIONS_CSV = ROOT / "questions.csv"
RAW_DIR = ROOT / "data" / "raw"
LOCK_FILE = ROOT / "corpus.lock.json"
# Format déclaré dans sources.csv -> extension attendue du fichier
FORMATS = {
    "pdf": ".pdf",
    "html": ".html",
    "docx": ".docx",
    "txt": ".txt",
}
# Hôtes autorisés en http (sans TLS), uniquement pour des tests locaux
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
# Nom de fichier sûr : minuscules, chiffres, "_", "-" et "." uniquement.
SAFE_FILENAME = re.compile(r"^[a-z0-9][a-z0-9_.-]*$")


# ---------------------------------------------------------------------------
# Lecture et validation de sources.csv
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Source:
    """Une ligne de sources.csv, c'est-à-dire un document du corpus."""

    filename: str
    format: str
    sector: str
    title: str
    publisher: str
    url: str
    access_date: str
    license: str


# Colonnes attendues dans sources.csv : ce sont les champs de la classe Source
COLUMNS = [field.name for field in fields(Source)]


class SourcesError(ValueError):
    """
    Erreur levée quand sources.csv est mal formé.

    L'attribut `errors` contient tous les problèmes trouvés pour pouvoir tout renvoyer d'un coup.
    """

    def __init__(self, errors):
        super().__init__("\n".join(errors))
        self.errors = errors


def validate_source(source):
    """Renvoie la liste des problèmes d'une ligne de sources.csv."""
    errors = []

    # Le nom de fichier doit être sûr
    if not SAFE_FILENAME.match(source.filename) or ".." in source.filename:
        errors.append(f"nom de fichier invalide \"{source.filename}\" (minuscules, chiffres, '_', '-', '.' uniquement, sans dossier)")

    # Le format doit être connu, et l'extension du fichier doit lui correspondre
    if source.format not in FORMATS:
        errors.append(f"format \"{source.format}\" inconnu (attendu : {', '.join(FORMATS)})")
    elif not source.filename.endswith(FORMATS[source.format]):
        errors.append(f"l'extension de \"{source.filename}\" ne correspond pas au format {source.format}")

    # L'URL doit être en https, sauf vers la machine locale (tests)
    url = urlsplit(source.url)
    is_https = url.scheme == "https" and url.netloc
    is_local_http = url.scheme == "http" and url.hostname in LOCAL_HOSTS
    if not (is_https or is_local_http):
        errors.append(f"URL \"{source.url}\" invalide (https:// obligatoire)")

    # Les autres colonnes ne doivent pas être vides
    for column in ("title", "publisher", "sector", "access_date", "license"):
        if not getattr(source, column):
            errors.append(f"colonne \"{column}\" vide")

    return errors


def load_sources(path=SOURCES_CSV):
    """Lit et valide sources.csv. Lève une SourcesError avec toutes les erreurs d'un coup."""
    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        # Vérifie que l'en-tête contient toutes les colonnes
        header = reader.fieldnames or []
        missing = []
        for column in COLUMNS:
            if column not in header:
                missing.append(column)
        if missing:
            raise SourcesError([f"colonnes manquantes dans {path.name} : {', '.join(missing)}"])

        # Lecture et validation de chaque ligne.
        sources = []
        errors = []
        seen_filenames = set()
        
        for line_number, row in enumerate(reader, start=2): # La ligne 1 est l'en-tête
            # Construction de la Source (une cellule vide vaut None : on la remplace par "")
            values = {}
            for column in COLUMNS:
                values[column] = (row[column] or "").strip()
            source = Source(**values)

            # Problèmes propres à la ligne
            for error in validate_source(source):
                errors.append(f"ligne {line_number} : {error}")

            # Deux lignes ne peuvent pas écrire dans le même fichier
            if source.filename in seen_filenames:
                errors.append(f"ligne {line_number} : fichier \"{source.filename}\" en double")
            seen_filenames.add(source.filename)

            sources.append(source)

    if errors:
        raise SourcesError(errors)
    return sources


# ---------------------------------------------------------------------------
# Détection du format réel d'un contenu
# ---------------------------------------------------------------------------

def detect_format(data):
    """
    Devine le format réel d'un contenu à partir de ses premiers octets.

    On ne se fie ni à l'extension ni à l'en-tête HTTP : un lien mort renvoie souvent une page HTML d'erreur avec un code 200.
    Renvoie "pdf", "docx", "html", "txt",
    ou None si le contenu n'est d'aucun de ces formats.
    """
    # PDF : le fichier commence toujours par "%PDF-"
    if data.startswith(b"%PDF-"):
        return "pdf"

    # DOCX : c'est une archive zip ("PK" au début) qui contient word/document.xml
    if data.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if "word/document.xml" in archive.namelist():
                    return "docx"
                return None
        except zipfile.BadZipFile:
            return None

    # Un octet nul n'apparaît jamais dans du texte, c'est un format binaire inconnu
    start = data[:4096]
    if b"\x00" in start:
        return None

    # Décodage du début du contenu.
    # errors="replace" permets d'éviter qu'une coupure fasse échouer la détection
    text = start.decode("utf-8", errors="replace")
    if text.count("�") > 4:
        # Beaucoup de caractères illisibles, probablement un encodage ancien (latin-1)
        text = start.decode("latin-1")

    # HTML : une balise <!doctype html> ou <html> au début. Sinon, c'est du texte brut.
    # On retire d'abord l'éventuel BOM (﻿) et les espaces de début.
    head = text.lstrip("﻿ \t\r\n").lower()
    if head.startswith("<!doctype html") or "<html" in head[:1024]:
        return "html"
    return "txt"


# ---------------------------------------------------------------------------
# Empreintes SHA-256 et corpus.lock.json
# ---------------------------------------------------------------------------

def sha256(data):
    """Empreinte SHA-256 d'un contenu en mémoire."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    """Empreinte SHA-256 d'un fichier, lu par blocs de 1 Mo pour ne pas tout charger en mémoire."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while True:
            block = file.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def read_lock(path=LOCK_FILE):
    """Lit corpus.lock.json. Renvoie un dictionnaire vide s'il n'existe pas encore."""
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_lock(entries, path=LOCK_FILE):
    """Écrit corpus.lock.json. Les clés sont triées pour que les différences Git restent lisibles."""
    content = json.dumps(entries, ensure_ascii=False, indent=2, sort_keys=True)
    path.write_text(content + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Extraction de texte (pour check.py)
#
# Ce n'est PAS le parseur du projet, le but ici est seulement de vérifier
# qu'un fichier contient du texte, pour repérer les PDF scannés ou les pages vides.
# ---------------------------------------------------------------------------

class HTMLTextExtractor(HTMLParser):
    """Récupère le texte d'une page HTML en ignorant le JavaScript et le CSS."""

    # Balises dont le contenu n'est pas du texte visible
    IGNORED_TAGS = {"script", "style", "noscript", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        # Nombre de balises ignorées actuellement ouvertes (elles peuvent s'imbriquer)
        self.ignored_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.IGNORED_TAGS:
            self.ignored_depth += 1

    def handle_endtag(self, tag):
        if tag in self.IGNORED_TAGS and self.ignored_depth > 0:
            self.ignored_depth -= 1

    def handle_data(self, data):
        # On ne garde le texte que s'il n'est pas à l'intérieur d'une balise ignorée
        if self.ignored_depth == 0:
            self.parts.append(data)


def preview_text(path, file_format):
    """
    Extrait grossièrement le texte d'un fichier pour le contrôler.

    Renvoie None si le format ne peut pas être lu.
    """
    if file_format == "txt":
        return path.read_text(encoding="utf-8", errors="replace")

    if file_format == "html":
        extractor = HTMLTextExtractor()
        extractor.feed(path.read_text(encoding="utf-8", errors="replace"))
        return " ".join(extractor.parts)

    if file_format == "docx":
        # Le texte d'un .docx est dans word/document.xml, à l'intérieur des balises <w:t>
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml").decode("utf-8", errors="replace")
        text_runs = re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml)
        return " ".join(text_runs)

    if file_format == "pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            return None

        # Les 5 premières pages suffisent pour savoir si le texte est extractible
        reader = PdfReader(path)
        page_texts = []
        for page in reader.pages[:5]:
            page_texts.append(page.extract_text() or "")
        return " ".join(page_texts)

    return None


def count_words(text):
    """Nombre de mots d'un texte (suites de lettres ou de chiffres)."""
    return len(re.findall(r"\w+", text))


# ---------------------------------------------------------------------------
# Lecture de questions.csv
# ---------------------------------------------------------------------------

def load_questions(path=QUESTIONS_CSV):
    """Lit questions.csv."""
    questions = []

    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for line_number, row in enumerate(reader, start=2): # La ligne 1 est l'en-tête

            # Une virgule non protégée par des guillemets décale toute la ligne
            if None in row or None in row.values():
                raise ValueError(f"{path.name}, ligne {line_number} : mauvais nombre de colonnes (un texte contenant une virgule doit être entre guillemets)")

            # La colonne sources peut contenir plusieurs fichiers séparés par ";"
            sources = []
            for filename in row["sources"].split(";"):
                if filename.strip():
                    sources.append(filename.strip())

            questions.append({
                "id": row["id"].strip(),
                "question": row["question"].strip(),
                "answer": row["answer"].strip(),
                "excerpt": row["excerpt"].strip(),
                "sources": sources,
            })

    return questions
