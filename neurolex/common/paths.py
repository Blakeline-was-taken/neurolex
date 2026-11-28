"""
Chemins du projet.

Tous les fichiers et dossiers utilisés par le pipeline sont définis ici, à un seul endroit.
"""

import os

from pathlib import Path


# Racine du projet
ROOT = Path(__file__).resolve().parent.parent.parent

# Fichiers de référence, versionnés
SOURCES_CSV = ROOT / "sources.csv"        # liste des documents du corpus
QUESTIONS_CSV = ROOT / "questions.csv"    # questions de validation
LOCK_FILE = ROOT / "corpus.lock.json"     # empreintes des documents téléchargés

# Données produites par le pipeline, non versionnées (voir .gitignore)
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"                # étape 1 : documents téléchargés
CLEAN_DIR = DATA_DIR / "clean"            # étape 2 : textes nettoyés
VECTORS_DIR = DATA_DIR / "vectors"        # étape 3 : passages et vecteurs
RAG_DIR = DATA_DIR / "rag"                # étape 5 : évaluation des réponses
ANALYTICS_DIR = DATA_DIR / "analytics"    # étape 7 : indicateurs sur le corpus


def choose_chroma_dir():
    """
    Choisit le dossier de la base vectorielle (étape 4).

    Par défaut, la base est dans data/chroma/, comme les autres données. Mais sous Windows, Chroma n'arrive pas à relire
    son index depuis un chemin qui contient un caractère non ASCII (le dossier "Hypermédia" par exemple).
    Dans ce cas, la base est placée dans le dossier local de l'utilisateur (%LOCALAPPDATA%\\neurolex\\chroma).
    """

    # Un emplacement choisi explicitement avec la variable d'environnement NEUROLEX_CHROMA_DIR est prioritaire
    chosen_dir = os.environ.get("NEUROLEX_CHROMA_DIR")
    if chosen_dir:
        return Path(chosen_dir)

    # Emplacement par défaut, utilisé si son chemin ne pose pas de problème
    default_dir = DATA_DIR / "chroma"
    is_windows = os.name == "nt"
    if not is_windows or str(default_dir).isascii():
        return default_dir

    # Sous Windows avec un chemin accentué : dossier local de l'utilisateur
    # (LOCALAPPDATA existe toujours sous Windows, le dossier personnel n'est qu'une sécurité)
    local_dir = os.environ.get("LOCALAPPDATA", str(Path.home()))
    return Path(local_dir) / "neurolex" / "chroma"


CHROMA_DIR = choose_chroma_dir()          # étape 4 : base vectorielle
