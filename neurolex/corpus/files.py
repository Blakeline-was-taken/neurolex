"""
Outils sur les fichiers du corpus.

- Détection du format réel d'un fichier
- Empreintes SHA-256 et le fichier corpus.lock.json
- Extraction de texte rapide, utilisée seulement pour contrôler le corpus
"""

import hashlib
import io
import json
import re
import zipfile

from html.parser import HTMLParser
from neurolex.common.paths import LOCK_FILE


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
    if text.count("\ufffd") > 4:
        # Beaucoup de caractères illisibles, probablement un encodage ancien (latin-1)
        text = start.decode("latin-1")

    # HTML : une balise <!doctype html> ou <html> au début. Sinon, c'est du texte brut.
    # On retire d'abord l'éventuel BOM (marque d'ordre des octets, U+FEFF) et les espaces de début.
    head = text.lstrip("\ufeff \t\r\n").lower()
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
