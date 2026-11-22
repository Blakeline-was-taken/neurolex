"""
Lecture et validation de sources.csv, la liste des documents du corpus.

Utilisé par l'étape 1 (téléchargement, contrôle) et l'étape 2 (extraction du texte).
"""

import csv
import re

from dataclasses import dataclass, fields
from urllib.parse import urlsplit
from neurolex.common.paths import SOURCES_CSV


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


# Colonnes attendues dans sources.csv (champs de la classe Source)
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
