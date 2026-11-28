"""
Étape 8 : recette de bout en bout.

uvicorn neurolex.api.app:app      (dans un premier terminal, avec Ollama lancé)
python -m neurolex.recette        (dans un second terminal)

Vérifie toute la chaîne en passant par l'API REST, comme le fait l'interface web :
1. la base est remplie (GET /stats)
2. le modèle par défaut est installé dans Ollama (GET /models)
3. la recherche renvoie des passages (POST /search)
4. le RAG répond aux questions de validation, avec les bonnes sources (POST /chat)
5. les indicateurs de l'onglet Analyse sont disponibles et cohérents avec la base (GET /analytics)
6. l'interface web est servie (GET /)

Le bilan est affiché et enregistré dans data/rag/recette.json.
"""

import json
import sys
import time
import urllib.error
import urllib.request

from neurolex.common.paths import RAG_DIR
from neurolex.common.questions import load_questions
from neurolex.rag.evaluate import contains_number, expected_number


# Adresse de l'API (celle de uvicorn par défaut)
API_URL = "http://127.0.0.1:8000"
# Délai maximal d'une requête en secondes
TIMEOUT = 300


class RecetteError(Exception):
    """Une étape de la recette a échoué."""


# ---------------------------------------------------------------------------
# Appels à l'API
# ---------------------------------------------------------------------------

def call_api(method, path, payload=None):
    """Appelle une route de l'API et renvoie le corps de la réponse (JSON décodé, ou texte pour une page HTML)."""
    headers = {}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(API_URL + path, data=body, headers=headers, method=method)

    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            content = response.read().decode("utf-8")
            if response.headers.get_content_type() == "application/json":
                return json.loads(content)
            return content

    # L'API a répondu par une erreur (409, 503...), son message est dans "detail"
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RecetteError(f"{method} {path} : erreur {error.code} {detail}") from error

    # L'API ne répond pas du tout
    except urllib.error.URLError as error:
        raise RecetteError(f"l'API ne répond pas sur {API_URL} : lancer uvicorn neurolex.api.app:app") from error


# ---------------------------------------------------------------------------
# Les étapes de la recette
# ---------------------------------------------------------------------------

# Chaque étape renvoie un message pour l'affichage, et une valeur utile à la suite de la recette

def check_stats():
    """1. La base est remplie. Renvoie le nombre de passages."""
    stats = call_api("GET", "/stats")
    if stats["chunk_count"] == 0:
        raise RecetteError("la base est vide")
    message = f"{stats['chunk_count']} passages, {len(stats['by_source'])} documents, modèle {stats['model']}"
    return message, stats["chunk_count"]


def check_models():
    """2. Le modèle par défaut est installé dans Ollama."""
    models = call_api("GET", "/models")
    if models["default"] not in models["installed"]:
        raise RecetteError(f"le modèle {models['default']} n'est pas installé : lancer ollama pull {models['default']}")
    return f"modèle par défaut {models['default']}, {len(models['installed'])} modèles installés", True


def check_search():
    """3. La recherche renvoie des passages, avec leurs sources."""
    result = call_api("POST", "/search", {"question": "Quelle est la puissance de l'usine marémotrice de la Rance ?", "k": 5})
    if len(result["passages"]) != 5:
        raise RecetteError(f"{len(result['passages'])} passages renvoyés au lieu de 5")
    best = result["passages"][0]
    return f"meilleur passage : {best['source']} (score {best['score']:.3f})", True


def check_chat(questions):
    """
    4. Le RAG répond aux questions de validation.
    Renvoie le résultat de chaque question, et lève une erreur seulement si l'API ne répond pas.
    """
    results = []
    for question in questions:
        start = time.perf_counter()
        response = call_api("POST", "/chat", {"question": question["question"]})
        duration = time.perf_counter() - start

        # Q0 doit être refusée. Les autres doivent contenir le chiffre attendu et citer le bon document.
        cited_sources = []
        for source in response["sources"]:
            cited_sources.append(source["source"])

        if question["sources"]:
            answer_ok = contains_number(response["answer"], expected_number(question))
            source_ok = False
            for source in cited_sources:
                if source in question["sources"]:
                    source_ok = True
        else:
            answer_ok = response["refused"]
            source_ok = None

        results.append({
            "id": question["id"],
            "question": question["question"],
            "answer": response["answer"],
            "answer_ok": answer_ok,
            "source_ok": source_ok,
            "cited_sources": cited_sources,
            "duration_s": round(duration, 1),
        })

        # Une ligne par question, au fur et à mesure
        verdict = "FAUX"
        if answer_ok:
            verdict = "ok"
        source_text = ""
        if source_ok is True:
            source_text = "source ok"
        elif source_ok is False:
            source_text = "SOURCE ABSENTE"
        print(f"     {question['id']:<5}réponse {verdict:<6}{source_text:<16}{duration:5.1f} s")

    return f"{len(results)} questions posées", results


def check_analytics(stats_passages):
    """5. Les indicateurs sont disponibles, et comptent autant de passages que la base."""
    indicators = call_api("GET", "/analytics")
    for key in ("by_format", "by_sector", "documents", "passage_sizes", "keywords", "top_words", "projection"):
        if key not in indicators:
            raise RecetteError(f"indicateur {key} absent")

    passages = indicators["summary"]["passages"]
    if passages != stats_passages:
        raise RecetteError(f"{passages} passages dans les indicateurs, {stats_passages} dans la base : relancer l'API")
    message = f"{len(indicators['projection']['points'])} points sur la carte, {len(indicators['keywords']['documents'])} documents"
    return message, True


def check_interface():
    """6. L'interface web est servie."""
    page = call_api("GET", "/")
    if "NeuroLex" not in page:
        raise RecetteError("la page d'accueil ne contient pas l'interface")
    return "page servie", True


# ---------------------------------------------------------------------------
# Programme principal
# ---------------------------------------------------------------------------

def run_step(number, title, function, *arguments):
    """Lance une étape et affiche son résultat. Renvoie la valeur renvoyée par l'étape, ou None si elle a échoué."""
    print(f"{number}. {title}")
    try:
        message, value = function(*arguments)
    except RecetteError as error:
        print(f"   ÉCHEC : {error}\n")
        return None

    print(f"   ok : {message}\n")
    return value


def main():
    print(f"Recette de NeuroLex sur {API_URL}\n")
    questions = load_questions()

    # Si la base est vide ou l'API arrêtée, inutile d'aller plus loin
    stats_passages = run_step(1, "Base vectorielle (GET /stats)", check_stats)
    if stats_passages is None:
        return 1

    models_ok = run_step(2, "LLM local (GET /models)", check_models) is not None
    search_ok = run_step(3, "Recherche (POST /search)", check_search) is not None

    # Le RAG n'est testé que si le modèle est disponible
    chat_results = []
    if models_ok:
        title = f"RAG sur les {len(questions)} questions de validation (POST /chat)"
        results = run_step(4, title, check_chat, questions)
        if results is not None:
            chat_results = results
    else:
        print("4. RAG : ignoré, le modèle n'est pas disponible\n")

    analytics_ok = run_step(5, "Indicateurs (GET /analytics)", check_analytics, stats_passages) is not None
    interface_ok = run_step(6, "Interface web (GET /)", check_interface) is not None

    # Bilan du RAG
    answers_ok = 0
    sources_ok = 0
    source_count = 0
    refusal_ok = None
    for result in chat_results:
        if result["source_ok"] is None:
            refusal_ok = result["answer_ok"]
            continue
        source_count += 1
        if result["answer_ok"]:
            answers_ok += 1
        if result["source_ok"]:
            sources_ok += 1

    all_ok = models_ok and search_ok and analytics_ok and interface_ok
    chain_text = "ÉCHEC"
    if all_ok:
        chain_text = "ok"
    refusal_text = "NON"
    if refusal_ok:
        refusal_text = "oui"

    print("Bilan")
    print("-" * 40)
    print(f"API, LLM, recherche, indicateurs, interface : {chain_text}")
    if chat_results:
        print(f"Réponses justes                             : {answers_ok}/{source_count}")
        print(f"Bonne source citée                          : {sources_ok}/{source_count}")
        print(f"Question hors corpus refusée                : {refusal_text}")

    # Enregistrement, pour le rapport
    RAG_DIR.mkdir(parents=True, exist_ok=True)
    output = RAG_DIR / "recette.json"
    report = {
        "api_url": API_URL,
        "passages": stats_passages,
        "steps_ok": {"models": models_ok, "search": search_ok, "analytics": analytics_ok, "interface": interface_ok},
        "answers_ok": answers_ok,
        "sources_ok": sources_ok,
        "question_count": source_count,
        "refusal_ok": refusal_ok,
        "results": chat_results,
    }
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDétail des réponses : {output}")

    if not all_ok:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
