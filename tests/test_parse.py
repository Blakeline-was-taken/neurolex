"""
Tests du nettoyage et de la conversion des formats (étape 2).

python -m pytest tests/test_parse.py
"""

from neurolex.preprocessing.parse import clean, convert_link, convert_template, fix_encoding, read_txt


# Caractères spéciaux écrits par leur code, pour qu'ils restent visibles dans le code
NO_BREAK_SPACE = chr(0x00A0)
NARROW_NO_BREAK_SPACE = chr(0x202F)
RIGHT_APOSTROPHE = chr(0x2019)
LIGATURE_FI = chr(0xFB01)


# ---------------------------------------------------------------------------
# clean()
# ---------------------------------------------------------------------------

def test_clean_joins_hyphenated_word():
    # Mot coupé en fin de ligne, suite en minuscule : le tiret disparaît
    assert clean("pho-\ntovoltaïque") == "photovoltaïque"


def test_clean_keeps_hyphen_before_capital():
    # Suite en majuscule : c'est un nom composé, le tiret reste
    assert clean("Hauts-de-\nFrance") == "Hauts-de-France"


def test_clean_multiple_spaces():
    assert clean("20   GW") == "20 GW"


def test_clean_special_spaces():
    # Les espaces insécables deviennent des espaces normales
    text = "20" + NO_BREAK_SPACE + "GW et 15,8" + NARROW_NO_BREAK_SPACE + "%"
    assert clean(text) == "20 GW et 15,8 %"


def test_clean_apostrophe_and_ligature():
    text = "l" + RIGHT_APOSTROPHE + "ef" + LIGATURE_FI + "cacité"
    assert clean(text) == "l'efficacité"


def test_clean_pdf_spacing():
    # Défauts d'espacement typiques des PDF
    assert clean("d ' action") == "d'action"
    assert clean("7 ,2 %") == "7,2 %"


def test_clean_rejoins_broken_sentence():
    # Une phrase coupée en deux lignes est recollée, une phrase terminée ouvre un nouveau paragraphe
    text = "La production a augmenté\nde 4 % en 2024.\nLe parc éolien progresse."
    assert clean(text) == "La production a augmenté de 4 % en 2024.\n\nLe parc éolien progresse."


def test_clean_removes_lines_without_letters():
    assert clean("Titre.\n***\nSuite.") == "Titre.\n\nSuite."


def test_clean_keeps_table_rows_together():
    text = "Filière | Puissance\néolien | 23,5 GW\nsolaire | 24,3 GW"
    assert clean(text) == text


def test_clean_empty_text():
    assert clean("") == ""


# ---------------------------------------------------------------------------
# Encodage
# ---------------------------------------------------------------------------

def test_fix_encoding_repairs_latin1():
    # "é" encodé en UTF-8 puis lu en latin-1 donne "Ã©"
    broken = "énergie".encode("utf-8").decode("latin-1")
    assert fix_encoding(broken) == "énergie"


def test_fix_encoding_leaves_correct_text():
    assert fix_encoding("énergie") == "énergie"


# ---------------------------------------------------------------------------
# Wikitexte
# ---------------------------------------------------------------------------

def test_convert_template_unit():
    assert convert_template("Unité|240|MW") == "240 MW"
    assert convert_template("Unité|60|km|2") == "60 km²"


def test_convert_template_removes_unknown_templates():
    assert convert_template("Infobox Centrale|nom=Rance") == ""


def test_convert_link():
    assert convert_link("Énergie marémotrice|marémotrice") == "marémotrice"
    assert convert_link("Bretagne") == "Bretagne"
    assert convert_link("Fichier:Rance.jpg|vignette") == ""


def test_read_txt_nested_templates_and_headings(tmp_path):
    # Modèle et lien imbriqués, titre de section, référence à supprimer
    path = tmp_path / "test.txt"
    path.write_text("== Caractéristiques ==\nL'usine a une puissance de {{Unité|240|[[Mégawatt|MW]]}}.<ref>Source</ref>\n", encoding="utf-8")
    text = read_txt(path)

    assert "## Caractéristiques" in text
    assert "240 MW" in text
    assert "Source" not in text
