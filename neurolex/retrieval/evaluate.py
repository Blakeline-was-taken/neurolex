"""
Étape 4 : évaluation de la recherche dans la base vectorielle.

python -m neurolex.retrieval.evaluate

Pose les questions de validation de questions.csv à la base Chroma, et affiche pour chacune le rang du premier passage pertinent.

Les rangs doivent être les mêmes que ceux obtenus par la comparaison de l'étape 3 pour la configuration retenue.
C'est la preuve que le passage par la base ne dégrade pas la recherche.
"""

import json
import sys

from neurolex.common.paths import VECTORS_DIR
from neurolex.common.questions import load_questions
from neurolex.retrieval.store import StoreNotIndexedError, VectorStore


# Nombre de passages demandés à la base. Au-delà, la question compte comme ratée
MAX_RANK = 10


def first_relevant_rank(results, question):
    """Rang du premier passage pertinent parmi les résultats, ou None s'il n'y en a pas."""
    for result in results:
        if result["source"] in question["sources"] and question["excerpt"] in result["text"]:
            return result["rank"]
    return None


def expected_ranks(model_name, chunk_size):
    """
    Rangs obtenus par la comparaison de l'étape 3 pour la même configuration, s'ils sont disponibles.

    Renvoie None si comparison.json n'existe pas ou ne contient pas cette configuration.
    """
    path = VECTORS_DIR / "comparison.json"
    if not path.exists():
        return None

    for result in json.loads(path.read_text(encoding="utf-8")):
        if result["model"] == model_name and result["chunk_size"] == chunk_size:
            return result["ranks"]
    return None


def main():
    store = VectorStore()

    # La base doit avoir été remplie (python -m neurolex.retrieval.index, ou POST /index)
    try:
        stats = store.stats()
    except StoreNotIndexedError as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1
    print(f"Base : {stats['chunk_count']} passages, modèle {stats['model']}, passages de {stats['chunk_size']} caractères\n")

    # Seules les questions dont la réponse est dans le corpus (Q0 est hors corpus)
    questions = []
    for question in load_questions():
        if question["sources"]:
            questions.append(question)

    # Rangs de référence, ceux de l'étape 3 pour la même configuration
    reference = expected_ranks(stats["model"], stats["chunk_size"])

    # Recherche de chaque question dans la base
    print(f"{'question':<10}{'rang':>6}{'étape 3':>10}  meilleur passage")
    print("-" * 100)
    found_count = 0
    identical = True
    for question in questions:
        results = store.search(question["question"], k=MAX_RANK)
        rank = first_relevant_rank(results, question)
        if rank is not None:
            found_count += 1

        # Comparaison avec le rang obtenu à l'étape 3
        reference_rank = None
        if reference is not None:
            reference_rank = reference.get(question["id"])
            if reference_rank != rank:
                identical = False

        # Affichage (rang, rang de référence et source du meilleur passage)
        rank_text = "-"
        if rank is not None:
            rank_text = str(rank)

        # "?" : pas de référence disponible
        reference_text = "?"
        if reference is not None:
            # "-" : question ratée à l'étape 3
            reference_text = "-"
            if reference_rank is not None:
                reference_text = str(reference_rank)

        best = results[0]
        best_text = f"{best['source']} (score {best['score']:.3f})"
        print(f"{question['id']:<10}{rank_text:>6}{reference_text:>10}  {best_text}")

    # Bilan
    print(f"\n{found_count}/{len(questions)} questions avec un passage pertinent dans les {MAX_RANK} premiers.")
    if reference is None:
        print("Pas de résultats de l'étape 3 pour cette configuration : comparaison impossible.")
    elif identical:
        print("Rangs identiques à ceux de l'étape 3 : la base ne dégrade pas la recherche.")
    else:
        print("Certains rangs diffèrent de l'étape 3 (voir le rapport, section 4.7).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
