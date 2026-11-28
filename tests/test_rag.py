"""
Tests de l'analyse des réponses du LLM (étape 5).

python -m pytest tests/test_rag.py

Ces tests n'appellent ni Ollama ni la base, seules les fonctions qui lisent les réponses sont testées.
"""

from neurolex.rag.evaluate import contains_number, expected_number
from neurolex.rag.pipeline import build_messages, cited_numbers, is_refusal


# ---------------------------------------------------------------------------
# Citations et refus
# ---------------------------------------------------------------------------

def test_cited_numbers_simple():
    assert cited_numbers("La puissance est de 240 MW [1].", 5) == [1]


def test_cited_numbers_groups():
    assert cited_numbers("Voir [1, 3] et [2; 3].", 5) == [1, 2, 3]


def test_cited_numbers_ignores_invented_numbers():
    # Le passage 7 n'existe pas quand le LLM n'en a reçu que 5
    assert cited_numbers("Voir [2] et [7].", 5) == [2]


def test_cited_numbers_ignores_other_brackets():
    assert cited_numbers("Voir [note] et [].", 5) == []


def test_is_refusal():
    assert is_refusal("Je ne sais pas d'après les documents.")
    # Apostrophe typographique
    assert is_refusal("Je ne sais pas d" + chr(0x2019) + "après les documents.")
    assert not is_refusal("La puissance est de 240 MW [1].")


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------

def test_build_messages_numbers_passages():
    passages = [
        {"number": 1, "title": "Usine de la Rance", "publisher": "Wikipédia", "page": None, "section": "", "text": "Puissance de 240 MW."},
        {"number": 2, "title": "Bilan électrique", "publisher": "RTE", "page": 12, "section": "Parc", "text": "Le parc hydraulique."},
    ]
    messages = build_messages("Quelle puissance ?", passages)

    # Les consignes, puis le contexte et la question
    assert messages[0]["role"] == "system"
    user_message = messages[1]["content"]
    assert "[1] Usine de la Rance (Wikipédia)" in user_message
    assert "[2] Bilan électrique (RTE), page 12" in user_message
    assert user_message.endswith("Question : Quelle puissance ?")


# ---------------------------------------------------------------------------
# Vérification des chiffres (évaluation)
# ---------------------------------------------------------------------------

def test_expected_number():
    assert expected_number({"excerpt": "15,8 %"}) == "15,8"
    assert expected_number({"excerpt": "1 243 TWh"}) == "1243"


def test_contains_number_variants():
    # Virgule ou point décimal, avec ou sans espace des milliers
    assert contains_number("La part est de 15.8 %.", "15,8")
    assert contains_number("Objectif : 1 243 TWh.", "1243")


def test_contains_number_rejects_partial_match():
    # "44" ne doit être trouvé ni dans "1443" ni dans "44,5"
    assert not contains_number("1443 TWh", "44")
    assert not contains_number("44,5 TWh", "44")
    assert contains_number("44 TWh en 2030", "44")
