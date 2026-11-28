"""
Étape 2 : extraction et nettoyage du texte de tous les documents du corpus.

python -m neurolex.preprocessing.parse

Lit les fichiers contenus dans data/raw/

Produit les fichiers data/clean/<document>.json

Chaque document passe par 4 temps :
1. Lire       : un lecteur par format (read_pdf, read_html, read_docx, read_txt)
2. Filtrer    : retirer ce qui n'est pas du contenu (en-têtes, menus, références...)
3. Normaliser : clean(), commune à tous les formats
4. Exporter   : un fichier JSON par document, avec ses métadonnées
"""

import json
import re
import sys
import unicodedata
import docx
import pypdf

from collections import Counter
from datetime import date
from urllib.parse import urlsplit
from bs4 import BeautifulSoup, NavigableString

from neurolex.common.paths import CLEAN_DIR, RAW_DIR
from neurolex.common.questions import load_questions
from neurolex.common.sources import load_sources
from neurolex.common.text import count_words


# En dessous, l'extraction a probablement raté quelque chose
MIN_WORDS = 200


# ---------------------------------------------------------------------------
# 1. PDF
# ---------------------------------------------------------------------------

def read_pdf(path):
    """Lit un PDF et renvoie la liste de ses pages."""
    reader = pypdf.PdfReader(path)

    # Extraction du texte brut, page par page, sous forme de listes de lignes
    pages = []
    for page in reader.pages:
        raw_text = page.extract_text() or ""
        lines = []
        for line in raw_text.splitlines():
            lines.append(line.strip())
        pages.append(lines)

    # Repérage des en-têtes et pieds de page, répétés d'une page à l'autre
    repeated = find_repeated_lines(pages)

    # Pour chaque page, on ne garde que les lignes non vides qui ne sont pas du bruit
    result = []
    for page_number, lines in enumerate(pages, start=1):
        kept_lines = []
        for line in lines:
            if line and not is_pdf_noise(line, repeated):
                kept_lines.append(line)
        result.append({"page": page_number, "text": "\n".join(kept_lines)})
    return result


def line_signature(line):
    """
    Version d'une ligne dont les chiffres sont remplacés par "#".

    "Page 11 sur 42" et "Page 12 sur 42" ont ainsi la même signature "page # sur #".
    """
    return re.sub(r"\d+", "#", line.lower())


def find_repeated_lines(pages):
    """
    Renvoie les signatures des lignes présentes sur au moins la moitié des pages.

    Ce sont les en-têtes et pieds de page.
    """
    # Sur un document très court, une ligne répétée n'a rien de suspect
    if len(pages) < 4:
        return set()

    # Nombre de pages sur lesquelles apparaît chaque signature.
    # On utilise un ensemble par page pour ne compter une ligne qu'une fois par page.
    counts = Counter()
    for lines in pages:
        signatures = set()
        for line in lines:
            if line:
                signatures.add(line_signature(line))
        counts.update(signatures)

    # On garde les signatures présentes sur au moins la moitié des pages
    repeated = set()
    for signature, count in counts.items():
        if count >= len(pages) / 2:
            repeated.add(signature)
    return repeated


def is_pdf_noise(line, repeated):
    """Indique si une ligne de PDF est du bruit de mise en page."""
    # En-tête ou pied de page
    if line_signature(line) in repeated:
        return True
    # Numéro de page isolé (1 à 3 chiffres seuls sur la ligne)
    if re.fullmatch(r"\d{1,3}", line):
        return True
    # Ligne de sommaire : "Titre ....... 196"
    if re.search(r"\.{5,}\s*\d+$", line):
        return True

    return False


# ---------------------------------------------------------------------------
# 2. HTML
# ---------------------------------------------------------------------------

# Conteneur du contenu principal, site par site.
# Le reste de la page (menus, pied de page, boutons de partage) est ignoré d'office.
CONTAINERS = {
    "fr.wikipedia.org": ".mw-parser-output",
    "www.ecologie.gouv.fr": "div.node--view-mode-full",
    "www.statistiques.developpement-durable.gouv.fr": "article.full",
}
# Éléments à retirer à l'intérieur du conteneur
ELEMENTS_TO_REMOVE = [
    # Éléments qui ne contiennent jamais de texte utile
    "script", "style", "noscript", "svg", "img", "button", "form", "dialog", "nav",
    # Wikipédia : appels de note, liens "modifier", palettes, références, bandeaux
    "sup.reference", ".mw-editsection", ".navbox", ".references", ".reference-cadre", ".bandeau-container", ".metadata", ".noprint",
    # Sites du gouvernement (système de design de l'État) : fil d'Ariane, partage
    ".breadcrumb", ".fr-share", ".fr-btns-group",
]
# Sections sans contenu utile, on les retire jusqu'au titre suivant.
# Fin d'article Wikipédia, puis bas de page des pages du SDES.
EXCLUDED_SECTIONS = {
    "notes et références", "références", "voir aussi", "liens externes",
    "bibliographie", "annexes", "articles connexes", "notes",
    "publications associées", "mots clés", "partager cet article",
}
# Balises qui forment un bloc de texte à elles seules
TEXT_BLOCK_TAGS = {"p", "figcaption", "dt", "dd", "blockquote", "pre", "caption"}
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


def read_html(path, url):
    """
    Lit une page HTML et renvoie son contenu principal en texte.

    Les blocs (paragraphes, titres, listes, tableaux) sont séparés par une ligne vide.
    """
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "html.parser")

    # Choix du conteneur (celui du site s'il est connu, sinon <main>, sinon la page entière)
    container = None
    selector = CONTAINERS.get(urlsplit(url).hostname)
    if selector:
        container = soup.select_one(selector)
    if container is None:
        container = soup.find("main")
    if container is None:
        container = soup.body

    # Suppression du bruit à l'intérieur du conteneur
    for selector in ELEMENTS_TO_REMOVE:
        for element in container.select(selector):
            element.decompose()

    # On transforme les sauts de ligne <br> en vrais retours à la ligne
    for line_break in container.find_all("br"):
        line_break.replace_with("\n")

    # Conversion de l'arbre HTML en blocs, puis retrait des sections inutiles
    blocks = []
    html_to_blocks(container, blocks)
    blocks = remove_excluded_sections(blocks)
    return "\n\n".join(blocks)


def inline_text(element):
    """Texte d'un élément avec espaces normalisés."""
    # `get_text(" ")` ajoute une espace entre chaque balise, et "d<span>’</span>énergie" deviendrait "d ’ énergie"
    words = element.get_text("").split()
    # Pour palier à ça, on colle les morceaux sans séparateur
    return " ".join(words)


def html_to_blocks(element, blocks):
    """Parcourt l'arbre HTML et ajoute les paragraphes, titres, listes et tableaux à `blocks`."""
    for child in element.children:

        # Texte libre directement dans un conteneur (et pas entre deux cellules ou items)
        if isinstance(child, NavigableString):
            text = " ".join(str(child).split())
            if text and child.parent.name not in ("table", "tr", "ul", "ol"):
                blocks.append(text)
            continue

        # Titre : Marqués "## " pour que l'étape 3 puisse découper par section
        if child.name in HEADING_TAGS:
            blocks.append("## " + inline_text(child))

        # Paragraphe, légende, citation...
        elif child.name in TEXT_BLOCK_TAGS:
            blocks.append(inline_text(child))

        # Liste : Un bloc "- " par élément
        elif child.name in ("ul", "ol"):
            for item in child.find_all("li", recursive=False):
                blocks.append("- " + inline_text(item))

        # Tableau : une ligne par rangée, cellules séparées par " | "
        elif child.name == "table":
            blocks.append(table_to_text(child))

        # On descends à l'intérieur des conteneurs (div, section, article, figure...)
        else:
            html_to_blocks(child, blocks)


def table_to_text(table):
    """Convertit un tableau HTML en texte : une ligne par rangée, cellules séparées par " | "."""
    lines = []
    for row in table.find_all("tr"):
        cells = []
        for cell in row.find_all(["th", "td"]):
            cells.append(inline_text(cell))
        # On ignore les rangées entièrement vides
        if any(cells):
            lines.append(" | ".join(cells))
    return "\n".join(lines)


def remove_excluded_sections(blocks):
    """Retire les sections de EXCLUDED_SECTIONS, de leur titre jusqu'au titre suivant."""
    kept_blocks = []
    excluding = False

    for block in blocks:
        # Chaque nouveau titre décide si la section qui commence est gardée ou non
        if block.startswith("## "):
            title = block[3:].strip().lower()
            excluding = title in EXCLUDED_SECTIONS

        if not excluding:
            kept_blocks.append(block)

    return kept_blocks


# ---------------------------------------------------------------------------
# 3. DOCX
# ---------------------------------------------------------------------------

def read_docx(path):
    """Lit un document Word : paragraphes et tableaux dans l'ordre du document."""
    document = docx.Document(path)
    blocks = []

    for element in document.iter_inner_content():

        # Tableau : une ligne par rangée, cellules séparées par " | "
        if isinstance(element, docx.table.Table):
            lines = []
            for row in element.rows:
                cells = []
                previous = None
                for cell in row.cells:
                    # Une cellule fusionnée sur plusieurs colonnes est renvoyée une fois par colonne (même objet _tc), on ne la garde qu'une fois
                    if cell._tc is previous:
                        continue
                    previous = cell._tc
                    cells.append(cell.text.strip())
                lines.append(" | ".join(cells))
            blocks.append("\n".join(lines))
            continue

        # Paragraphe vide : ignoré
        text = element.text.strip()
        if not text:
            continue

        # Nom du style Word ("Heading 1", "List Paragraph"...), en minuscules
        style = ""
        if element.style is not None and element.style.name:
            style = element.style.name.lower()

        if style.startswith(("heading", "titre")):
            blocks.append("## " + text)
        elif "list" in style or "liste" in style:
            blocks.append("- " + text)
        else:
            blocks.append(text)

    return "\n\n".join(blocks)


# ---------------------------------------------------------------------------
# 4. TXT (wikitexte)
# ---------------------------------------------------------------------------

# On évite de supprimer les modèles wiki qui ont du contenu.
TEMPLATES_TO_KEEP = {
    "unité", "nombre", "nobr", "nowrap", "date", "date-", "date+", "formatnum",
    "citation", "lang", "langue", "co2", "euro", "s", "s-", "numéro", "n°",
}
SUPERSCRIPTS = {"2": "²", "3": "³"}


def convert_template(content):
    """Convertit l'intérieur d'un modèle {{...}} (sans les accolades) en texte."""
    parts = []
    for part in content.split("|"):
        parts.append(part.strip())
    name = parts[0].lower()

    # {{formatnum:1234}} -> "1234"
    if name.startswith("formatnum:"):
        return name.split(":", 1)[1]

    # On supprime les Modèles sans contenu utile
    if name not in TEMPLATES_TO_KEEP:
        return ""

    # On ignore les paramètres nommés ("clé=valeur")
    values = []
    for part in parts[1:]:
        if "=" not in part:
            values.append(part)

    # {{Unité|60|km|2}} -> "60 km²"
    if name == "unité" and len(values) >= 2:
        unit = values[1]
        if len(values) >= 3:
            unit += SUPERSCRIPTS.get(values[2], values[2])
        return f"{values[0]} {unit}"

    # Les autres modèles qui ont besoin d'un traitement particulier
    if name in ("lang", "langue"):
        # {{lang|en|texte}} -> "texte"
        if values:
            return values[-1]
        return ""
    if name == "citation":
        if values:
            return f"\"{values[0]}\""
        return ""
    if name in ("s", "s-"):
        # {{s-|XX}} -> "XXe siècle"
        if values:
            return f"{values[0]}e siècle"
        return ""
    if name == "co2":
        return "CO2"
    if name == "euro":
        if values:
            return f"{values[0]} €"
        return "€"
    if name in ("numéro", "n°"):
        if values:
            return "n°" + values[0]
        return "n°"

    # On mets les paramètres bout à bout
    return " ".join(values)


def convert_link(link):
    """
    Convertit l'intérieur d'un lien [[...]] en texte.

    - [[cible|texte]] -> texte
    - [[cible]]       -> cible
    - fichiers, images et catégories -> rien
    """
    target, _, text = link.partition("|")

    if re.match(r"(fichier|file|image|catégorie|category)\s*:", target, re.I):
        return ""
    if text:
        return text
    return target


def read_txt(path):
    """Lit un fichier de wikitexte et le convertit en texte lisible."""
    text = path.read_text(encoding="utf-8", errors="replace")

    # Suppression des éléments sans contenu utile
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)                      # commentaires
    text = re.sub(r"<ref[^>/]*/>", "", text)                                # références vides : <ref name="x" />
    text = re.sub(r"<ref[^>]*>.*?</ref>", "", text, flags=re.S)             # références
    text = re.sub(r"<gallery[^>]*>.*?</gallery>", "", text, flags=re.S)     # galeries d'images
    text = re.sub(r"\{\|.*?\|\}", "", text, flags=re.S)                     # tableaux wiki : rares et peu lisibles
    text = re.sub(r"__[A-Z]+__", "", text)                                  # mots magiques : __NOTOC__...

    # Liens et modèles peuvent s'imbriquer ({{nombre|240|[[watt|MW]]}}).
    while True:
        # Ces motifs capturent les éléments sans crochets ni accolades à l'intérieur, soit les plus intérieurs.
        # On recommence jusqu'à ce qu'il n'en reste plus.
        new_text = re.sub(r"\[\[([^\[\]]*)\]\]", lambda match: convert_link(match.group(1)), text)
        new_text = re.sub(r"\{\{([^{}]*)\}\}", lambda match: convert_template(match.group(1)), new_text)
        if new_text == text:
            break
        text = new_text

    # Liens externes
    # [http://... texte] convertis
    text = re.sub(r"\[https?://\S+ ([^\]]+)\]", r"\1", text)
    # [http://...] supprimés
    text = re.sub(r"\[https?://\S+\]", "", text)

    # Mise en forme
    text = re.sub(r"'{2,}", "", text)  # gras et italique convertis en ''texte'' et '''texte''' respectivement
    text = re.sub(r"<sup>(\d)</sup>", lambda match: SUPERSCRIPTS.get(match.group(1), match.group(1)), text)
    text = re.sub(r"<[^>]+>", "", text)  # balises HTML restantes

    # Conversion ligne par ligne en blocs (titres, listes et paragraphes)
    blocks = []
    for line in text.splitlines():
        line = line.strip()
        heading = re.fullmatch(r"(=+)\s*(.*?)\s*=+", line)

        if heading:
            # "== Titre ==" -> "## Titre"
            blocks.append("## " + heading.group(2))
        elif re.match(r"[*#]+", line):
            # "* élément" ou "# élément" -> "- élément"
            blocks.append("- " + line.lstrip("*# "))
        elif line:
            blocks.append(line)

    blocks = remove_excluded_sections(blocks)
    return "\n\n".join(blocks)


# ---------------------------------------------------------------------------
# Nettoyage commun
# ---------------------------------------------------------------------------

# Caractères à remplacer, avec leur code Unicode
REPLACEMENTS = {
    # Espaces insécables et fines -> espace normale
    "\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u2007": " ",
    # Trait d'union conditionnel et caractères invisibles -> rien
    "\u00ad": "", "\u200b": "", "\ufeff": "",
    # Ligatures -> lettres séparées
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl",
    # Apostrophes typographiques -> apostrophe simple
    "\u2019": "'", "\u2018": "'", "\u02bc": "'",
    # Puces, dont celles des polices Wingdings/Symbol
    "\u2022": "-", "\u25aa": "-", "\u25ba": "-", "\uf0a7": "-", "\uf0b7": "-", "\uf0d8": "-", "\uf076": "-", "\uf0fc": "-",
}
# Ponctuations qui terminent une phrase
SENTENCE_END = (".", "!", "?", ":", "»", ";")


def fix_encoding(text):
    """Corrige un texte UTF-8 lu par erreur en latin-1 : "Ã©" -> "é"."""
    if "Ã" not in text:
        return text
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def clean(text):
    """Normalise un texte extrait, quel que soit son format d'origine."""
    # Encodage, normalisation Unicode (recomposition des accents) et caractères spéciaux
    text = fix_encoding(text)
    text = unicodedata.normalize("NFC", text)
    for old, new in REPLACEMENTS.items():
        text = text.replace(old, new)

    # Mots coupés en fin de ligne.
    # Suite en minuscule : "re-\nprésentative" -> "représentative".
    # Suite en majuscule : nom composé, on garde le tiret ("Hauts-de-\nFrance" -> "Hauts-de-France").
    text = re.sub(r"(\w)-[ \t]*\n[ \t]*([a-zàâäçéèêëîïôöûùüÿœ])", r"\1\2", text)
    text = re.sub(r"(\w)-[ \t]*\n[ \t]*([A-ZÀÂÇÉÈÊËÎÏÔÛÙÜŒ])", r"\1-\2", text)

    # Défauts d'espacement laissés par l'extraction des PDF
    text = re.sub(r"\b(qu|[cdjlmnst]) ?' ?(?=\w)", r"\1'", text, flags=re.I)  # "d ' action" -> "d'action"
    text = re.sub(r"(\d) ,(\d)", r"\1,\2", text)                              # "7 ,2 %" -> "7,2 %"
    text = re.sub(r"(\w) -([a-zàâçéèêëîïôûùüœ])", r"\1-\2", text)             # "macro -économiques"
    text = re.sub(r"[ \t]+", " ", text)                                       # espaces multiples
    text = re.sub(r"(?<=[\w)]) ([,.)])(?!\d)", r"\1", text)                   # espace avant une virgule ou un point

    # Reconstruction des paragraphes, bloc par bloc
    paragraphs = []
    for block in re.split(r"\n\s*\n", text):

        # Lignes du bloc, sans celles qui n'ont ni lettre ni chiffre ("***", "--", "©")
        lines = []
        for line in block.splitlines():
            line = line.strip()
            if re.search(r"\w", line):
                lines.append(line)

        current = ""
        for line in lines:
            # Rangées d'un même tableau
            last_line = current.rsplit("\n", 1)[-1] # dernière ligne du paragraphe en cours.
            if " | " in line and " | " in last_line:
                current += "\n" + line
                continue

            # La ligne commence-t-elle un nouveau paragraphe ?
            starts_new_paragraph = (
                not current
                or current.endswith(SENTENCE_END)  # la phrase précédente est terminée
                or line.startswith(("- ", "## "))  # élément de liste ou titre
                or " | " in line                   # rangée de tableau
            )
            if starts_new_paragraph:
                if current:
                    paragraphs.append(current)
                current = line
            else:
                # La phrase continue, on recolle la ligne à la précédente
                current += " " + line

        if current:
            paragraphs.append(current)

    return "\n\n".join(paragraphs)


# ---------------------------------------------------------------------------
# Traitement d'un document et export
# ---------------------------------------------------------------------------

def process_document(source):
    """Lit et nettoie un document, puis renvoie le dictionnaire qui sera écrit en JSON."""
    path = RAW_DIR / source.filename
    pages = None

    # Lecture et nettoyage selon le format
    if source.format == "pdf":
        # Les PDF sont nettoyés page par page
        pages = []
        for page in read_pdf(path):
            page_text = clean(page["text"])
            # Les pages vides après nettoyage sont retirées
            if page_text:
                pages.append({"page": page["page"], "text": page_text})

        page_texts = []
        for page in pages:
            page_texts.append(page["text"])
        text = "\n\n".join(page_texts)

    elif source.format == "html":
        text = clean(read_html(path, source.url))
    elif source.format == "docx":
        text = clean(read_docx(path))
    else:
        text = clean(read_txt(path))

    # Document final contenant les métadonnées de sources.csv, les statistiques et le texte
    document = {
        "source": source.filename,
        "format": source.format,
        "title": source.title,
        "publisher": source.publisher,
        "sector": source.sector,
        "url": source.url,
        "license": source.license,
        "access_date": source.access_date,
        "processed_date": date.today().isoformat(),
        "char_count": len(text),
        "word_count": count_words(text),
        "text": text,
    }

    # Pour un PDF, on garde aussi le texte page par page, pour citer la page à l'étape 5
    if pages is not None:
        document["pages"] = pages

    return document


# ---------------------------------------------------------------------------
# Contrôle des réponses aux questions de validation
# ---------------------------------------------------------------------------

def check_answers():
    """
    Vérifie que l'extrait attendu de chaque question (questions.csv) est toujours
    présent dans le texte nettoyé d'au moins un de ses documents sources.

    Renvoie le nombre de réponses introuvables.
    """
    print("\nRéponses des questions de validation dans le texte nettoyé :")
    missing_count = 0

    for question in load_questions():

        # Question hors corpus (Q0), rien à vérifier
        if not question["sources"]:
            continue

        # On cherche l'extrait dans chacun des documents sources
        found = False
        unprocessed = []
        for filename in question["sources"]:
            path = CLEAN_DIR / (filename + ".json")
            if not path.exists():
                unprocessed.append(filename)
                continue
            text = json.loads(path.read_text(encoding="utf-8"))["text"]
            if question["excerpt"] in text:
                found = True

        # État OK, ABSENT, ou ?? si un document source n'a pas pu être traité
        if found:
            status = "OK"
        elif unprocessed:
            status = "??"
        else:
            status = "ABSENT"
        if not found:
            missing_count += 1

        sources_text = ", ".join(question["sources"])
        print(f"  {question['id']:<4} {status:<6} \"{question['excerpt']}\" dans {sources_text}")

    return missing_count


def main():
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    sources = load_sources()
    error_count = 0

    print(f"{'fichier':<55}{'format':<7}{'mots':>8}{'pages':>7}  état")
    print("-" * 85)

    for source in sources:
        try:
            document = process_document(source)
        except Exception as error:
            print(f"{source.filename:<55}{source.format:<7}{'':>8}{'':>7}  ERREUR {type(error).__name__}: {error}")
            error_count += 1
            # Un document illisible ne doit pas arrêter le traitement des autres.
            continue

        # Écriture du JSON
        output_path = CLEAN_DIR / (source.filename + ".json")
        output_path.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")

        # Ligne du tableau récapitulatif
        page_count = ""
        if "pages" in document:
            page_count = len(document["pages"])
        status = "ok"
        if document["word_count"] < MIN_WORDS:
            status = "peu de texte"
        print(f"{source.filename:<55}{source.format:<7}{document['word_count']:>8}{page_count:>7}  {status}")

    # Vérification des réponses et bilan
    missing_count = check_answers()
    written_count = len(sources) - error_count
    print(f"\n{written_count} document(s) écrit(s) dans {CLEAN_DIR}, {error_count} erreur(s), {missing_count} réponse(s) introuvable(s).")

    if error_count or missing_count:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
