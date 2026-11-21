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

ROOT = Path(__file__).resolve().parent.parent
SOURCES_CSV = ROOT / "sources.csv"
RAW_DIR = ROOT / "data" / "raw"
LOCK_FILE = ROOT / "corpus.lock.json"

# Traduction du format déclaré dans sources.csv en extension attendue du fichier
FORMATS = {"pdf": ".pdf", "html": ".html", "docx": ".docx", "txt": ".txt"}
# Hôtes autorisés en http (sans TLS) pour les tests locaux.
HOTES_LOCAUX = {"127.0.0.1", "localhost"}
# Cette conversion s'assure que le nom du fichier est sûr. Pas de dossier, pas de "..", pas de caractère exotique, etc.
_NOM_FICHIER_SUR = re.compile(r"^[a-z0-9][a-z0-9_.-]*$")


@dataclass(frozen=True)
class Source:
    """Une ligne de sources.csv."""
    fichier: str
    format: str
    filiere: str
    titre: str
    editeur: str
    url: str
    date_acces: str
    licence: str


# Toutes les colonnes du fichier sources.csv
COLONNES = [f.name for f in fields(Source)]


class SourcesError(ValueError):
    """Dans le cas où sources.csv est mal formé, cette classe liste chaque problème trouvé."""
    def __init__(self, erreurs):
        super().__init__("\n".join(erreurs))
        self.erreurs = erreurs


def valider_source(s):
    """Renvoie la liste des problèmes d'une ligne (liste vide si elle est valide)."""
    erreurs = []
    if not _NOM_FICHIER_SUR.match(s.fichier) or ".." in s.fichier:
        erreurs.append(f"nom de fichier invalide \"{s.fichier}\" (minuscules, chiffres, '_', '-', '.' uniquement, sans dossier)")
    if s.format not in FORMATS:
        erreurs.append(f"format \"{s.format}\" inconnu (attendu : {', '.join(FORMATS)})")
    elif not s.fichier.endswith(FORMATS[s.format]):
        erreurs.append(f"l'extension de \"{s.fichier}\" ne correspond pas au format {s.format}")
    
    url = urlsplit(s.url)
    if (url.scheme == "https" and url.netloc) or (url.scheme == "http" and url.hostname in HOTES_LOCAUX):
        pass
    else:
        erreurs.append(f"URL \"{s.url}\" invalide (https:// obligatoire)")

    for colonne in ("titre", "editeur", "filiere", "date_acces", "licence"):
        if not getattr(s, colonne):
            erreurs.append(f"colonne \"{colonne}\" vide")
    
    return erreurs


def charger_sources(chemin = SOURCES_CSV):
    """Lit et valide sources.csv. Lève une SourcesError avec toutes les erreurs d'un coup."""
    with open(chemin, newline="", encoding="utf-8") as f:
        lecteur = csv.DictReader(f)

        manquantes = [c for c in COLONNES if c not in (lecteur.fieldnames or [])]
        if manquantes:
            raise SourcesError([f"colonnes manquantes dans {chemin.name} : {', '.join(manquantes)}"])
        
        sources, erreurs, vus = [], [], set()
        for numero, ligne in enumerate(lecteur, start=2): # La ligne 1 est l'en-tête : la première donnée est donc la ligne 2.
            source = Source(**{c: (ligne[c] or "").strip() for c in COLONNES})
            erreurs += [f"ligne {numero} : {e}" for e in valider_source(source)]
            if source.fichier in vus:
                erreurs.append(f"ligne {numero} : fichier \"{source.fichier}\" en double")
            vus.add(source.fichier)
            sources.append(source)

    if erreurs:
        raise SourcesError(erreurs)
    return sources


def detecter_format(donnees):
    """Devine le format réel d'un contenu à partir de ses premiers octets."""
    if donnees.startswith(b"%PDF-"):
        return "pdf"
    
    if donnees.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(donnees)) as z:
                return "docx" if "word/document.xml" in z.namelist() else None
        except zipfile.BadZipFile:
            return None
    
    debut = donnees[:4096]
    if b"\x00" in debut:
        return None  # binaire inconnu
    
    # Une coupure au milieu d'un caractère accentué en fin de bloc ne doit pas faire échouer la détection
    texte = debut.decode("utf-8", errors="replace")
    if texte.count("�") > 4:
        # Probablement un encodage historique (latin-1) : on relit pour chercher les balises.
        texte = debut.decode("latin-1")
    
    tete = texte.lstrip("﻿ \t\r\n").lower()
    if tete.startswith("<!doctype html") or "<html" in tete[:1024]:
        return "html"
    
    return "txt"


def sha256(donnees):
    return hashlib.sha256(donnees).hexdigest()


def sha256_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def lire_lock(chemin = LOCK_FILE):
    if not chemin.exists():
        return {}
    return json.loads(chemin.read_text(encoding="utf-8"))


def ecrire_lock(entrees, chemin = LOCK_FILE):
    contenu = json.dumps(entrees, ensure_ascii=False, indent=2, sort_keys=True)
    chemin.write_text(contenu + "\n", encoding="utf-8")


# Estimation rapide de la quantité de texte extractible (pour check_corpus)
class _ExtracteurHTML(HTMLParser):
    """Récupère le texte d'une page en ignorant le js et les csv."""

    IGNORES = {"script", "style", "noscript", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.morceaux = []
        self._profondeur_ignoree = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.IGNORES:
            self._profondeur_ignoree += 1

    def handle_endtag(self, tag):
        if tag in self.IGNORES and self._profondeur_ignoree:
            self._profondeur_ignoree -= 1

    def handle_data(self, data):
        if not self._profondeur_ignoree:
            self.morceaux.append(data)


def texte_apercu(chemin, fmt):
    """Extrait grossièrement le texte d'un fichier pour le contrôler."""
    if fmt == "txt":
        return chemin.read_text(encoding="utf-8", errors="replace")

    if fmt == "html":
        p = _ExtracteurHTML()
        p.feed(chemin.read_text(encoding="utf-8", errors="replace"))
        return " ".join(p.morceaux)

    if fmt == "docx":
        with zipfile.ZipFile(chemin) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
        return " ".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml))

    if fmt == "pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            return None
        
        lecteur = PdfReader(chemin)
        # Les premières pages suffisent pour savoir si le texte est extractible.
        pages = lecteur.pages[:5]
        return " ".join((page.extract_text() or "") for page in pages)

    return None


def compter_mots(texte):
    return len(re.findall(r"\w+", texte))
