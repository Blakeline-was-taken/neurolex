"""
Étape 3 : comparaison des tailles de passages et des modèles d'embedding.

python -m neurolex.embedding.compare

Pour chaque configuration (modèle, taille, chevauchement), on découpe le corpus, on le
vectorise, puis on pose les questions de validation de questions.csv. Pour chaque
question, on cherche le rang du premier passage "pertinent" : un passage d'un des 
documents sources qui contient l'extrait attendu.

Mesures :
- Hit@1 : nombre de questions dont le meilleur passage est pertinent
- Hit@5 : nombre de questions avec un passage pertinent parmi les 5 premiers
- MRR   : moyenne de 1/rang (1 = toujours premier, 0,5 = toujours deuxième...)
"""

import json
import time
import numpy as np

from neurolex.common.paths import VECTORS_DIR
from neurolex.common.questions import load_questions
from neurolex.embedding.chunk import build_chunks, count_truncated, embed, load_model, text_to_embed


# Modèles comparés (voir le rapport, section 3.4)
MODELS = [
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",  # 118 M de paramètres, 384 dimensions
    "intfloat/multilingual-e5-small",                               # 118 M de paramètres, 384 dimensions
    # "BAAI/bge-m3",                                                # 568 M de paramètres, 1024 dimensions
]
# Tailles comparées : (taille du passage, chevauchement), en caractères
CHUNK_CONFIGS = [(300, 50), (500, 100), (800, 150), (1200, 200)]
# Au-delà de ce rang, la question compte comme ratée
MAX_RANK = 10


def first_relevant_rank(scores, chunks, question):
    """Rang (à partir de 1) du premier passage pertinent, ou None s'il est au-delà de MAX_RANK."""
    # np.argsort(-scores) donne les indices des passages, du plus similaire au moins similaire
    best_indices = np.argsort(-scores)[:MAX_RANK]

    for rank, index in enumerate(best_indices, start=1):
        chunk = chunks[index]
        if chunk["source"] in question["sources"] and question["excerpt"] in chunk["text"]:
            return rank
    return None


def evaluate(model, model_name, chunk_size, overlap, questions):
    """Évalue une configuration : découpage, vectorisation, puis rang de chaque question."""

    # Découpage et vectorisation du corpus (on mesure la durée de la vectorisation)
    chunks = build_chunks(chunk_size, overlap)
    texts = []
    for chunk in chunks:
        texts.append(text_to_embed(chunk))

    start = time.perf_counter()
    vectors = embed(model, model_name, texts)
    duration = time.perf_counter() - start

    # Vectorisation des questions
    question_texts = []
    for question in questions:
        question_texts.append(question["question"])
    question_vectors = embed(model, model_name, question_texts, is_query=True)

    # Similarité de chaque question avec chaque passage.
    # Vecteurs normalisés : le produit scalaire est égal au cosinus.
    # scores[i, j] = similarité entre la question i et le passage j.
    scores = question_vectors @ vectors.T

    # Rang du premier passage pertinent pour chaque question
    ranks = {}
    for i, question in enumerate(questions):
        ranks[question["id"]] = first_relevant_rank(scores[i], chunks, question)

    # Mesures, calculées sur les questions trouvées dans les MAX_RANK premiers passages
    found_ranks = []
    for rank in ranks.values():
        if rank is not None:
            found_ranks.append(rank)

    hit1 = sum(1 for rank in found_ranks if rank == 1)
    hit5 = sum(1 for rank in found_ranks if rank <= 5)
    reciprocal_sum = sum(1 / rank for rank in found_ranks)
    mrr = reciprocal_sum / len(questions)

    return {
        "model": model_name,
        "chunk_size": chunk_size,
        "chunk_overlap": overlap,
        "chunk_count": len(chunks),
        "truncated": count_truncated(model, texts) / len(texts),
        "duration_s": round(duration, 1),
        "hit1": hit1,
        "hit5": hit5,
        "mrr": round(mrr, 3),
        "ranks": ranks,
    }


def print_results(results, questions):
    """Affiche le tableau des mesures, puis le rang obtenu pour chaque question."""
    question_count = len(questions)

    # Tableau des mesures : une ligne par configuration
    print(f"\n{'modèle':<40}{'taille':>7}{'passages':>9}{'tronqués':>9}{'durée':>8}{'Hit@1':>7}{'Hit@5':>7}{'MRR':>7}")
    print("-" * 94)
    for result in results:
        short_name = result["model"].split("/")[-1]  # sans le préfixe "intfloat/"...

        model = f"{short_name:<40}"
        chunks = f"{result['chunk_size']:>7}{result['chunk_count']:>9}"
        processing = f"{result['truncated']:>9.0%}{result['duration_s']:>7.0f}s"
        metrics = f"{result['hit1']:>4}/{question_count}{result['hit5']:>4}/{question_count}{result['mrr']:>7.2f}"

        print(model + chunks + processing + metrics)

    # Rang de chaque question pour chaque configuration ("-" : au-delà du 10e)
    print("\nRang du premier passage pertinent pour chaque question (- : au-delà du 10e) :")
    header = f"{'':<47}"
    for question in questions:
        header += f"{question['id']:>5}"
    print(header)

    for result in results:
        short_name = result["model"].split("/")[-1]
        line = f"{short_name + ' / ' + str(result['chunk_size']):<47}"
        for question in questions:
            rank = result["ranks"][question["id"]]
            if rank is None:
                rank = "-"
            line += f"{rank:>5}"
        print(line)


def main():
    # Seules les questions dont la réponse est dans le corpus (Q0 est hors corpus)
    questions = []
    for question in load_questions():
        if question["sources"]:
            questions.append(question)

    # Évaluation de chaque configuration. Chaque modèle n'est chargé qu'une fois.
    results = []
    for model_name in MODELS:
        print(f"\n=== {model_name}")
        model = load_model(model_name)
        for chunk_size, overlap in CHUNK_CONFIGS:
            print(f"--- taille {chunk_size}, chevauchement {overlap}")
            results.append(evaluate(model, model_name, chunk_size, overlap, questions))

    # Affichage et sauvegarde des résultats détaillés
    print_results(results, questions)
    VECTORS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = VECTORS_DIR / "comparison.json"
    output_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nRésultats détaillés : {output_path}")


if __name__ == "__main__":
    main()
