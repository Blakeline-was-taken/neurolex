"""
Étape 5 : pipeline RAG.

Pour une question :
1. On cherche les passages les plus proches dans la base vectorielle (étape 4)
2. On écarte ceux dont le score est trop faible
3. On construit un prompt avec des consigne strictes
4. Le LLM local rédige la réponse
5. On retrouve les passages cités dans la réponse
"""

import re
import time

from neurolex.rag import llm


# Nombre de passages donnés au LLM.
K = 5
# Score minimal d'un passage pour être donné au LLM.
# Si aucun passage ne l'atteint, on répond "je ne sais pas" sans appeler le LLM.
MIN_SCORE = 0.80
# Nombre maximal de passages d'un même document dans le contexte (None : pas de limite).
# Sert à éviter qu'un gros document comme la PPE occupe toute la place (voir le rapport, section 5.5).
MAX_PER_SOURCE = None
# Quand MAX_PER_SOURCE est utilisé, on demande plus de candidats à la base pour pouvoir en écarter
CANDIDATE_FACTOR = 3
# Réponse quand le contexte ne permet pas de répondre
NO_ANSWER = "Je ne sais pas d'après les documents."
# Consignes données au LLM lues avant le contexte et la question
SYSTEM_PROMPT = f"""
Tu es un assistant qui répond à des questions sur les énergies renouvelables en France, à partir d'extraits de documents.

Règles à respecter :
1. Réponds uniquement à partir des passages du contexte. N'utilise jamais tes propres connaissances.
2. Si les passages ne permettent pas de répondre à la question, réponds seulement : \"{NO_ANSWER}\"
3. Après chaque information, cite entre crochets le numéro du passage d'où elle vient, par exemple [2].
4. Reprends les chiffres et les unités exactement comme ils sont écrits dans les passages.
5. Réponds en français, en quelques phrases au plus.
"""


# ---------------------------------------------------------------------------
# Recherche des passages
# ---------------------------------------------------------------------------

def retrieve(store, question, k=K, sector=None, source=None, max_per_source=MAX_PER_SOURCE):
    """
    Renvoie les passages à donner au LLM, numérotés à partir de 1.

    Les passages sous MIN_SCORE sont écartés. Si `max_per_source` est donné, on garde au plus ce nombre de passages par
    document, en allant chercher plus loin dans les résultats pour compléter.
    """
    # Nombre de candidats demandés à la base
    candidate_count = k
    if max_per_source is not None:
        candidate_count = k * CANDIDATE_FACTOR
    candidates = store.search(question, k=candidate_count, sector=sector, source=source)

    # Sélection des passages, du plus proche au moins proche
    passages = []
    count_by_source = {}
    for candidate in candidates:
        if len(passages) == k:
            break

        # Passage trop éloigné de la question.
        if candidate["score"] < MIN_SCORE:
            break

        # Document qui a déjà son quota de passages
        source_count = count_by_source.get(candidate["source"], 0)
        if max_per_source is not None and source_count >= max_per_source:
            continue

        count_by_source[candidate["source"]] = source_count + 1
        passages.append(candidate)

    # Numérotation des passages retenus (numéro que le LLM cite entre crochets)
    for number, passage in enumerate(passages, start=1):
        passage["number"] = number

    return passages


# ---------------------------------------------------------------------------
# Construction du prompt
# ---------------------------------------------------------------------------

def passage_header(passage):
    """
    En-tête d'un passage dans le contexte, par exemple :
    [2] Bilan électrique 2024 (RTE), page 12, section "Le parc de production"
    """
    header = f"[{passage['number']}] {passage['title']} ({passage['publisher']})"
    if passage.get("page") is not None:
        header += f", page {passage['page']}"
    if passage.get("section"):
        header += f", section \"{passage['section']}\""
    return header


def build_messages(question, passages):
    """Construit la conversation envoyée au LLM : les consignes, puis le contexte et la question."""

    # Les passages numérotés, chacun précédé de son en-tête, séparés par une ligne vide
    blocks = []
    for passage in passages:
        blocks.append(passage_header(passage) + "\n" + passage["text"])
    context = "\n\n".join(blocks)

    user_message = f"Contexte :\n\n{context}\n\nQuestion : {question}"

    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_message}]


# ---------------------------------------------------------------------------
# Analyse de la réponse
# ---------------------------------------------------------------------------

def cited_numbers(answer, passage_count):
    """
    Numéros des passages cités dans la réponse, triés et sans doublon.

    Reconnaît [2], mais aussi [1, 3] ou [1; 3].
    Les numéros qui ne correspondent à aucun passage (un modèle peut en inventer) sont ignorés.
    """
    numbers = set()

    # Contenu de chaque paire de crochets qui ne contient que des chiffres, des virgules, des points-virgules et des espaces
    for group in re.findall(r"\[([\d,;\s]+)\]", answer):
        for part in re.split(r"[,;]", group):
            part = part.strip()
            if part.isdigit() and 1 <= int(part) <= passage_count:
                numbers.add(int(part))

    return sorted(numbers)


def is_refusal(answer):
    """Indique si la réponse est un "je ne sais pas"."""
    # Les modèles écrivent l'apostrophe droite (') ou typographique (’)
    normalized = answer.lower().replace("’", "'")
    return "je ne sais pas" in normalized


# ---------------------------------------------------------------------------
# Pipeline complet
# ---------------------------------------------------------------------------

def answer_question(store, question, k=K, sector=None, source=None, model=llm.DEFAULT_MODEL, max_per_source=MAX_PER_SOURCE):
    """
    Répond à une question à partir du corpus.

    Renvoie la réponse, les passages cités (`sources`), tous les passages donnés au LLM (`passages`) et quelques mesures.
    Lève une LLMError si Ollama ne répond pas, et une StoreNotIndexedError si la base est vide.
    """
    start = time.perf_counter()

    # 1. et 2. Recherche des passages
    passages = retrieve(store, question, k=k, sector=sector, source=source, max_per_source=max_per_source)

    # Aucun passage assez proche, inutile d'appeler le LLM
    if not passages:
        return {
            "question": question,
            "answer": NO_ANSWER,
            "model": model,
            "refused": True,
            "llm_called": False,
            "sources": [],
            "passages": [],
            "duration_s": round(time.perf_counter() - start, 1),
            "prompt_tokens": None,
            "tokens_per_s": None,
        }

    # 3. et 4. Prompt, puis réponse du LLM
    messages = build_messages(question, passages)
    response = llm.chat(messages, model=model)
    answer = response["text"]

    # 5. Passages cités dans la réponse (les sources à afficher)
    numbers = cited_numbers(answer, len(passages))
    sources = []
    for passage in passages:
        if passage["number"] in numbers:
            sources.append(passage)

    return {
        "question": question,
        "answer": answer,
        "model": model,
        "refused": is_refusal(answer),
        "llm_called": True,
        "sources": sources,
        "passages": passages,
        "duration_s": round(time.perf_counter() - start, 1),
        "prompt_tokens": response["prompt_tokens"],
        "tokens_per_s": response["tokens_per_s"],
    }
