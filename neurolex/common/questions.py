"""Lecture de questions.csv, les questions de validation."""

import csv

from neurolex.common.paths import QUESTIONS_CSV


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
