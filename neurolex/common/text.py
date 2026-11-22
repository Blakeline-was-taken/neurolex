"""
Petits outils sur le texte, partagés par plusieurs étapes.
"""

import re


def count_words(text):
    """Nombre de mots d'un texte (suites de lettres ou de chiffres)."""
    return len(re.findall(r"\w+", text))
