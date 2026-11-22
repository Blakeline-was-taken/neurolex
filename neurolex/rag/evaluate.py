"""
Étape 5 : évaluation du pipeline RAG.

python -m neurolex.rag.evaluate

Deux parties :

1. Contexte donné au LLM. On compte les questions dont le contexte est nécessaire à la capacité du LLM à répondre.
   On affiche aussi le score du meilleur passage de chaque question, pour régler le seuil MIN_SCORE.

2. Réponses des LLM. Chaque modèle de MODELS répond aux questions de questions.csv, avec les réglages par défaut du pipeline.
   Pour chaque réponse, on vérifie la qualité de la réponse et la validité des sources. Ces vérifications sont approximatives,
   donc les réponses complètes sont enregistrées pour vérification dans data/rag/evaluation.json.
"""

import json
import re
import sys

from neurolex.common.paths import RAG_DIR
from neurolex.common.questions import load_questions
from neurolex.rag import llm
from neurolex.rag.pipeline import answer_question, retrieve
from neurolex.retrieval.store import StoreNotIndexedError, VectorStore


# Modèles comparés.
MODELS = ["gemma3:4b", "ministral-3:8b"]
# Réglages du contexte comparés dans la première partie (nombre de passages, limite par document ou None)
CONTEXT_CONFIGS = [(3, None), (5, None), (5, 2), (8, None)]


# ---------------------------------------------------------------------------
# Vérifications
# ---------------------------------------------------------------------------

def is_relevant(passage, question):
    """Un passage est pertinent s'il vient d'un des documents sources et contient l'extrait attendu."""
    return passage["source"] in question["sources"] and question["excerpt"] in passage["text"]


def expected_number(question):
    """
    Nombre attendu dans la réponse, tiré de l'extrait : "15,8 %" donne "15,8", "1 243 TWh" donne "1243".

    Les espaces entre les chiffres sont retirés, car les modèles écrivent "1 243", "1243" ou utilisent une espace insécable.
    """
    match = re.search(r"\d[\d\s]*(?:,\d+)?", question["excerpt"])
    return re.sub(r"\s", "", match.group())


def contains_number(answer, number):
    """
    Indique si la réponse contient le nombre attendu.

    La réponse est normalisée : "15.8" devient "15,8" et les espaces entre chiffres sont retirés ("1 243" devient "1243").
    Le nombre ne doit pas être collé à d'autres chiffres : "44" ne doit pas être trouvé dans "1443" ni dans "44,5".
    """
    # Point décimal entre deux chiffres → virgule
    normalized = re.sub(r"(?<=\d)\.(?=\d)", ",", answer)
    # Espaces (y compris insécables) entre deux chiffres → supprimés
    normalized = re.sub(r"(?<=\d)\s+(?=\d)", "", normalized)

    # (?<![\d,]) : pas de chiffre ni de virgule juste avant ; (?!\d|,\d) : pas de chiffre ni de décimale juste après
    pattern = r"(?<![\d,])" + re.escape(number) + r"(?!\d|,\d)"
    return re.search(pattern, normalized) is not None


# ---------------------------------------------------------------------------
# Partie 1 : contexte donné au LLM
# ---------------------------------------------------------------------------

def evaluate_context(store, questions):
    """Compare les réglages du contexte, sans appeler le LLM."""
    print("1. Contexte donné au LLM\n")

    # Score du meilleur passage de chaque question, y compris Q0 (hors corpus), pour régler MIN_SCORE
    print("Score du meilleur passage (le seuil MIN_SCORE doit rester en dessous de ceux des questions Q1 à Q10) :")
    for question in questions:
        best = store.search(question["question"], k=1)[0]
        label = "hors corpus"
        if question["sources"]:
            label = ""
        print(f"  {question['id']:<5}{best['score']:.3f}  {label}")
    print()

    # Pour chaque réglage, questions dont le contexte contient un passage pertinent
    in_corpus = []
    for question in questions:
        if question["sources"]:
            in_corpus.append(question)

    print(f"{'passages':>8}  {'limite/doc':>10}  {'contexte utile':>14}  questions manquées")
    print("-" * 70)
    for k, max_per_source in CONTEXT_CONFIGS:
        missed = []
        for question in in_corpus:
            passages = retrieve(store, question["question"], k=k, max_per_source=max_per_source)

            found = False
            for passage in passages:
                if is_relevant(passage, question):
                    found = True
            if not found:
                missed.append(question["id"])

        limit_text = "-"
        if max_per_source is not None:
            limit_text = str(max_per_source)
        useful = f"{len(in_corpus) - len(missed)}/{len(in_corpus)}"
        print(f"{k:>8}  {limit_text:>10}  {useful:>14}  {' '.join(missed)}")
    print()


# ---------------------------------------------------------------------------
# Partie 2 : réponses des LLM
# ---------------------------------------------------------------------------

def evaluate_model(store, model, questions):
    """Fait répondre un modèle à toutes les questions, et vérifie chaque réponse."""
    print(f"Modèle {model}")
    print("=" * 100)

    results = []
    for question in questions:
        result = answer_question(store, question["question"], model=model)

        # Vérification de la réponse.
        # Q0 (hors corpus) : la bonne réponse est un refus, et il n'y a pas de source à citer.
        # Autres questions : le chiffre attendu doit être présent, et un passage du bon document doit être cité.
        if question["sources"]:
            answer_ok = contains_number(result["answer"], expected_number(question))
            source_ok = False
            for source in result["sources"]:
                if source["source"] in question["sources"]:
                    source_ok = True
        else:
            answer_ok = result["refused"]
            source_ok = None

        # Affichage : verdicts, durée, puis la réponse complète
        answer_text = "RÉPONSE FAUSSE"
        if answer_ok:
            answer_text = "réponse ok"
        source_text = ""
        if source_ok is True:
            source_text = "source ok"
        elif source_ok is False:
            source_text = "SOURCE ABSENTE"
        print(f"{question['id']:<5}{answer_text:<16}{source_text:<16}{result['duration_s']:>6.1f} s")
        for line in result["answer"].splitlines():
            print(f"     | {line}")
        print()

        # Enregistrement, sans le texte des passages (trop long), mais avec leur source et leur page
        cited = []
        for source in result["sources"]:
            cited.append(source["number"])

        used_passages = []
        for passage in result["passages"]:
            used_passages.append({
                "number": passage["number"],
                "source": passage["source"],
                "page": passage.get("page"),
                "score": passage["score"],
                "relevant": is_relevant(passage, question),
            })
        results.append({
            "id": question["id"],
            "question": question["question"],
            "expected": question["answer"],
            "answer": result["answer"],
            "answer_ok": answer_ok,
            "source_ok": source_ok,
            "refused": result["refused"],
            "cited": cited,
            "passages": used_passages,
            "duration_s": result["duration_s"],
            "tokens_per_s": result["tokens_per_s"],
        })

    return results


def summarize(model, results):
    """Bilan d'un modèle (réponses justes, sources justes, durée et vitesse moyennes)."""
    answers_ok = 0
    sources_ok = 0
    source_total = 0
    durations = []
    speeds = []
    for result in results:
        if result["answer_ok"]:
            answers_ok += 1
        if result["source_ok"] is not None:
            source_total += 1
            if result["source_ok"]:
                sources_ok += 1
        durations.append(result["duration_s"])
        if result["tokens_per_s"] is not None:
            speeds.append(result["tokens_per_s"])

    mean_duration = sum(durations) / len(durations)
    mean_speed = None
    if speeds:
        mean_speed = round(sum(speeds) / len(speeds), 1)

    return {
        "model": model,
        "answers_ok": answers_ok,
        "question_count": len(results),
        "sources_ok": sources_ok,
        "source_count": source_total,
        "mean_duration_s": round(mean_duration, 1),
        "mean_tokens_per_s": mean_speed,
    }


def main():
    store = VectorStore()
    questions = load_questions()

    # Partie 1 : la base doit avoir été remplie (étape 4)
    try:
        evaluate_context(store, questions)
    except StoreNotIndexedError as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1

    # Partie 2 : Ollama doit être lancé, avec au moins un des modèles installé
    print("2. Réponses des LLM\n")
    try:
        installed = llm.installed_models()
    except llm.LLMError as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1

    models = []
    for model in MODELS:
        if model in installed:
            models.append(model)
        else:
            print(f"{model} n'est pas installé dans Ollama (ollama pull {model}) : ignoré")
    if not models:
        return 1

    # Réponses de chaque modèle
    all_results = {}
    summaries = []
    for model in models:
        results = evaluate_model(store, model, questions)
        all_results[model] = results
        summaries.append(summarize(model, results))

    # Enregistrement de toutes les réponses, pour les relire
    RAG_DIR.mkdir(parents=True, exist_ok=True)
    output = {"summaries": summaries, "results": all_results}
    (RAG_DIR / "evaluation.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")

    # Bilan
    print(f"{'modèle':<20}{'réponses':>10}{'sources':>10}{'durée moy.':>12}{'tokens/s':>10}")
    print("-" * 62)
    for summary in summaries:
        answers = f"{summary['answers_ok']}/{summary['question_count']}"
        sources = f"{summary['sources_ok']}/{summary['source_count']}"
        speed = "-"
        if summary["mean_tokens_per_s"] is not None:
            speed = f"{summary['mean_tokens_per_s']:.1f}"
        print(f"{summary['model']:<20}{answers:>10}{sources:>10}{summary['mean_duration_s']:>10.1f} s{speed:>10}")
    print(f"\nRéponses complètes : {RAG_DIR / 'evaluation.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
