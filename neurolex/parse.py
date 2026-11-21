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
from neurolex.corpus import RAW_DIR, ROOT, charger_sources


CLEAN_DIR = ROOT / "data" / "clean"
MOTS_MIN = 200  # en dessous, l'extraction a probablement raté quelque chose


# ---------------------------------------------------------------------------
# 1. PDF
# ---------------------------------------------------------------------------

def lire_pdf(chemin):
    """Renvoie la liste des pages."""
    lecteur = pypdf.PdfReader(chemin)
    pages = [[ligne.strip() for ligne in (page.extract_text() or "").splitlines()] for page in lecteur.pages]
    repetees = lignes_repetees(pages)

    resultat = []
    for numero, lignes in enumerate(pages, start=1):
        gardees = [l for l in lignes if l and not est_parasite_pdf(l, repetees)]
        resultat.append({"page": numero, "texte": "\n".join(gardees)})
    return resultat


def signature(ligne):
    """Une ligne dont on a remplacé les chiffres : "Page 11 sur 42" -> "Page # sur #"."""
    return re.sub(r"\d+", "#", ligne.lower())


def lignes_repetees(pages):
    """Lignes présentes sur au moins la moitié des pages : en-têtes et pieds de page."""
    if len(pages) < 4:  # sur un document très court, une répétition n'a rien de suspect
        return set()
    compte = Counter()
    for lignes in pages:
        compte.update({signature(l) for l in lignes if l})
    return {sig for sig, n in compte.items() if n >= len(pages) / 2}


def est_parasite_pdf(ligne, repetees):
    return (
        signature(ligne) in repetees
        or re.fullmatch(r"\d{1,3}", ligne) is not None  # numéro de page isolé
        or re.search(r"\.{5,}\s*\d+$", ligne) is not None  # ligne de sommaire "Titre ....... 196"
    )


# ---------------------------------------------------------------------------
# 2. HTML
# ---------------------------------------------------------------------------

# Conteneur du contenu principal, site par site. Le reste de la page (menus, pied de page, boutons de partage) est ignoré d'office.
CONTENEURS = {
    "fr.wikipedia.org": ".mw-parser-output",
    "www.ecologie.gouv.fr": "div.node--view-mode-full",
    "www.statistiques.developpement-durable.gouv.fr": "article.full",
}

# Éléments à retirer à l'intérieur du conteneur.
A_RETIRER = [
    "script", "style", "noscript", "svg", "img", "button", "form", "dialog", "nav",
    "sup.reference", ".mw-editsection", ".navbox", ".references", ".reference-cadre",
    ".bandeau-container", ".metadata", ".noprint",  # Wikipédia
    ".breadcrumb", ".fr-share", ".fr-btns-group",  # sites du gouvernement (DSFR)
]

# Sections de fin d'article Wikipédia, sans contenu utile pour répondre à une question.
SECTIONS_EXCLUES = {"notes et références", "références", "voir aussi", "liens externes",
                    "bibliographie", "annexes", "articles connexes", "notes",
                    "publications associées", "mots clés", "partager cet article"}  # pages SDES

BLOCS_TEXTE = {"p", "figcaption", "dt", "dd", "blockquote", "pre", "caption"}
TITRES = {"h1", "h2", "h3", "h4", "h5", "h6"}


def lire_html(chemin, url):
    soupe = BeautifulSoup(chemin.read_text(encoding="utf-8", errors="replace"), "html.parser")
    selecteur = CONTENEURS.get(urlsplit(url).hostname)
    conteneur = (selecteur and soupe.select_one(selecteur)) or soupe.find("main") or soupe.body

    for selecteur in A_RETIRER:
        for element in conteneur.select(selecteur):
            element.decompose()
    for br in conteneur.find_all("br"):
        br.replace_with("\n")

    blocs = []
    html_vers_blocs(conteneur, blocs)
    return "\n\n".join(retirer_sections_exclues(blocs))


def texte_inline(element):
    """Récupère le texte d'un élément."""
    # On est obligé de faire ça ici car get_text(" ") couperait "d<span>’</span>énergie" en "d ’ énergie".
    return " ".join(element.get_text("").split())


def html_vers_blocs(element, blocs):
    """Parcourt l'arbre HTML et produit une liste de paragraphes, titres, listes et tableaux."""
    for enfant in element.children:
        if isinstance(enfant, NavigableString):
            texte = " ".join(str(enfant).split())
            if texte and enfant.parent.name not in ("table", "tr", "ul", "ol"):
                blocs.append(texte)
            continue

        nom = enfant.name
        if nom in TITRES:
            blocs.append("## " + texte_inline(enfant))
        elif nom in BLOCS_TEXTE:
            blocs.append(texte_inline(enfant))
        elif nom in ("ul", "ol"):
            for li in enfant.find_all("li", recursive=False):
                blocs.append("- " + texte_inline(li))
        elif nom == "table":
            blocs.append(tableau_vers_texte(enfant))
        else:  # div, section, article, figure... : on descend
            html_vers_blocs(enfant, blocs)


def tableau_vers_texte(table):
    """Un tableau devient une ligne par rangée, cellules séparées par " | "."""
    lignes = []
    for tr in table.find_all("tr"):
        cellules = [texte_inline(c) for c in tr.find_all(["th", "td"])]
        if any(cellules):
            lignes.append(" | ".join(cellules))
    return "\n".join(lignes)


def retirer_sections_exclues(blocs):
    """Retire "Notes et références", "Voir aussi"... jusqu'au titre suivant."""
    gardes, exclure = [], False
    for bloc in blocs:
        if bloc.startswith("## "):
            exclure = bloc[3:].strip().lower() in SECTIONS_EXCLUES
        if not exclure:
            gardes.append(bloc)
    return gardes


# ---------------------------------------------------------------------------
# 3. DOCX
# ---------------------------------------------------------------------------

def lire_docx(chemin):
    """Paragraphes et tableaux dans l'ordre du document."""
    document = docx.Document(chemin)
    blocs = []
    for element in document.iter_inner_content():
        if isinstance(element, docx.table.Table):
            lignes = [" | ".join(c.text.strip() for c in rangee.cells) for rangee in element.rows]
            blocs.append("\n".join(lignes))
            continue

        texte = element.text.strip()
        if not texte:
            continue

        style = (element.style.name or "").lower() if element.style is not None else ""
        if style.startswith(("heading", "titre")):
            blocs.append("## " + texte)
        elif "list" in style or "liste" in style:
            blocs.append("- " + texte)
        else:
            blocs.append(texte)
            
    return "\n\n".join(blocs)


# ---------------------------------------------------------------------------
# 4. TXT (wikitexte)
# ---------------------------------------------------------------------------

# On veut garder les Modèles qui portent du contenu au lieu de les supprimer.
MODELES_A_GARDER = {"unité", "nombre", "nobr", "nowrap", "date", "date-", "date+", "formatnum",
                    "citation", "lang", "langue", "co2", "euro", "s", "s-", "numéro", "n°"}
EXPOSANTS = {"2": "²", "3": "³"}


def convertir_modele(contenu):
    """Convertit l'intérieur d'un modèle {{...}} (sans les accolades) en texte."""
    parties = [p.strip() for p in contenu.split("|")]
    nom = parties[0].lower()
    if nom.startswith("formatnum:"):
        return nom.split(":", 1)[1]
    if nom not in MODELES_A_GARDER:
        return ""  # infobox, lien web, ouvrage, référence nécessaire, portail...

    valeurs = [p for p in parties[1:] if "=" not in p]  # on ignore les paramètres nommés
    if nom == "unité" and len(valeurs) >= 2:
        # {{Unité|60|km|2}} -> "60 km²"
        unite = valeurs[1] + "".join(EXPOSANTS.get(v, v) for v in valeurs[2:3])
        return f"{valeurs[0]} {unite}"
    if nom in ("lang", "langue"):
        return valeurs[-1] if valeurs else ""
    if nom == "citation":
        return f"\"{valeurs[0]}\"" if valeurs else ""
    if nom in ("s", "s-"):
        return f"{valeurs[0]}e siècle" if valeurs else ""
    if nom == "co2":
        return "CO2"
    if nom == "euro":
        return f"{valeurs[0]} €" if valeurs else "€"
    if nom in ("numéro", "n°"):
        return "n°" + (valeurs[0] if valeurs else "")

    return " ".join(valeurs)  # nombre, nobr, date...


def convertir_lien(lien):
    """
    Convertit les ancres en un format lisible.
    - [[cible|texte]] -> texte
    - [[cible]] -> cible
    - Fichiers et catégories -> rien.
    """
    cible, _, texte = lien.partition("|")
    if re.match(r"(fichier|file|image|catégorie|category)\s*:", cible, re.I):
        return ""
    return texte or cible


def lire_txt(chemin):
    texte = chemin.read_text(encoding="utf-8", errors="replace")
    texte = re.sub(r"<!--.*?-->", "", texte, flags=re.S)
    texte = re.sub(r"<ref[^>/]*/>", "", texte)  # <ref name="x" />
    texte = re.sub(r"<ref[^>]*>.*?</ref>", "", texte, flags=re.S)
    texte = re.sub(r"<gallery[^>]*>.*?</gallery>", "", texte, flags=re.S)
    texte = re.sub(r"\{\|.*?\|\}", "", texte, flags=re.S)  # tableaux wiki, ils sont rares et peu lisibles, on les retire
    texte = re.sub(r"__[A-Z]+__", "", texte)  # __NOTOC__...

    # Liens et modèles peuvent s'imbriquer ({{nombre|240|[[watt|MW]]}}), donc
    # on traite toujours le plus intérieur d'abord, jusqu'à ce qu'il n'en reste plus.
    while True:
        nouveau = re.sub(r"\[\[([^\[\]]*)\]\]", lambda m: convertir_lien(m.group(1)), texte)
        nouveau = re.sub(r"\{\{([^{}]*)\}\}", lambda m: convertir_modele(m.group(1)), nouveau)
        if nouveau == texte:
            break
        texte = nouveau

    texte = re.sub(r"\[https?://\S+ ([^\]]+)\]", r"\1", texte)  # [http://... texte] -> texte
    texte = re.sub(r"\[https?://\S+\]", "", texte)
    texte = re.sub(r"'{2,}", "", texte)  # gras et italique
    texte = re.sub(r"<sup>(\d)</sup>", lambda m: EXPOSANTS.get(m.group(1), m.group(1)), texte)
    texte = re.sub(r"<[^>]+>", "", texte)  # balises HTML restantes

    blocs = []
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        titre = re.fullmatch(r"(=+)\s*(.*?)\s*=+", ligne)
        if titre:
            blocs.append("## " + titre.group(2))
        elif re.match(r"[*#]+", ligne):
            blocs.append("- " + ligne.lstrip("*# "))
        elif ligne:
            blocs.append(ligne)
    return "\n\n".join(retirer_sections_exclues(blocs))


# ---------------------------------------------------------------------------
# Nettoyage commun
# ---------------------------------------------------------------------------

REMPLACEMENTS = {
    " ": " ", " ": " ", " ": " ", " ": " ",                                         # espaces insécables et fines
    "­": "", "​": "", "﻿": "",                                                       # trait d'union conditionnel, espaces invisibles
    "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl",                        # ligatures
    "’": "'", "‘": "'", "ʼ": "'",                                                   # apostrophes typographiques
    "•": "-", "▪": "-", "►": "-", "": "-", "": "-", "": "-", "": "-", "": "-", # puces
}

FIN_DE_PHRASE = (".", "!", "?", ":", "»", ";")


def reparer_encodage(texte):
    """Corrige un texte UTF-8 lu par erreur en latin-1 : "Ã©" -> "é"."""
    if "Ã" not in texte:
        return texte
    try:
        return texte.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return texte


def clean(texte):
    """Normalise un texte extrait, quel que soit son format d'origine."""
    texte = unicodedata.normalize("NFC", reparer_encodage(texte))
    for ancien, nouveau in REMPLACEMENTS.items():
        texte = texte.replace(ancien, nouveau)

    # Mots coupés en fin de ligne.
    # Suite en minuscule : "re-\nprésentative" -> "représentative".
    # Suite en majuscule : nom composé, on garde le tiret ("Hauts-de-\nFrance" -> "Hauts-de-France").
    texte = re.sub(r"(\w)-[ \t]*\n[ \t]*([a-zàâäçéèêëîïôöûùüÿœ])", r"\1\2", texte)
    texte = re.sub(r"(\w)-[ \t]*\n[ \t]*([A-ZÀÂÇÉÈÊËÎÏÔÛÙÜŒ])", r"\1-\2", texte)

    # Défauts d'espacement laissés par l'extraction des PDF.
    texte = re.sub(r"\b(qu|[cdjlmnst]) ?' ?(?=\w)", r"\1'", texte, flags=re.I)  # "d ' action"
    texte = re.sub(r"(\d) ,(\d)", r"\1,\2", texte)  # "7 ,2 %" -> "7,2 %"
    texte = re.sub(r"(\w) -([a-zàâçéèêëîïôûùüœ])", r"\1-\2", texte)             # "macro -économiques"
    texte = re.sub(r"[ \t]+", " ", texte)
    texte = re.sub(r"(?<=[\w)]) ([,.)])(?!\d)", r"\1", texte)                   # espace avant virgule ou point

    paragraphes = []
    for bloc in re.split(r"\n\s*\n", texte):
        lignes = [l.strip() for l in bloc.splitlines()]
        lignes = [l for l in lignes if re.search(r"\w", l)]  # retire "***", "--", "©" seuls
        courant = ""
        for ligne in lignes:
            if " | " in ligne and " | " in courant.rsplit("\n", 1)[-1]:
                courant += "\n" + ligne  # rangées d'un même tableau : on les garde ensemble
                continue
            nouvelle_ligne = (
                not courant
                or courant.endswith(FIN_DE_PHRASE)
                or ligne.startswith(("- ", "## "))
                or " | " in ligne  # rangée de tableau
            )
            if nouvelle_ligne:
                if courant:
                    paragraphes.append(courant)
                courant = ligne
            else:
                courant += " " + ligne
        if courant:
            paragraphes.append(courant)

    return "\n\n".join(paragraphes)


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def compter_mots(texte):
    return len(re.findall(r"\w+", texte))


def traiter(source):
    """Lit, nettoie et renvoie le dictionnaire JSON d'un document."""
    chemin = RAW_DIR / source.fichier
    pages = None
    if source.format == "pdf":
        pages = [{"page": p["page"], "texte": clean(p["texte"])} for p in lire_pdf(chemin)]
        pages = [p for p in pages if p["texte"]]
        texte = "\n\n".join(p["texte"] for p in pages)
    elif source.format == "html":
        texte = clean(lire_html(chemin, source.url))
    elif source.format == "docx":
        texte = clean(lire_docx(chemin))
    else:
        texte = clean(lire_txt(chemin))

    document = {
        "source": source.fichier,
        "format": source.format,
        "titre": source.titre,
        "editeur": source.editeur,
        "filiere": source.filiere,
        "url": source.url,
        "licence": source.licence,
        "date_acces": source.date_acces,
        "date_traitement": date.today().isoformat(),
        "nb_caracteres": len(texte),
        "nb_mots": compter_mots(texte),
        "texte": texte,
    }
    if pages is not None:
        document["pages"] = pages  # pour citer la page d'un PDF à l'étape 5
    return document


# ---------------------------------------------------------------------------
# Contrôle : les réponses des questions de validation ont-elles survécu au nettoyage ?
# ---------------------------------------------------------------------------

# Pour chaque question, le document source et passage qui doit figurer dans le texte nettoyé.
REPONSES = {
    "Q1": ("sdes_enr_2025_resultats.html", "15,8 %"),
    "Q2": ("sdes_enr_2024_donnees_definitives.html", "388 TWh"),
    "Q3": ("sdes_tableau_de_bord_eolien_t4_2024.html", "23,5 GW"),
    "Q4": ("rte_bilan_electrique_2024_parc_production.pdf", "24,3 GW"),
    "Q5": ("panorama_electricite_renouvelable_2024.pdf", "33,9 %"),
    "Q6": ("ppe3_projet_consultation_2025.pdf", "1 243 TWh"),
    "Q7": ("ecologie_biogaz.html", "44 TWh"),
    "Q8": ("rapport_presentation_decret_seuils_oa.docx", "100 kWc"),
    "Q9": ("wikipedia_usine_maremotrice_rance.txt", "240 MW"),
    "Q10": ("wikipedia_parc_eolien_mer_saint_nazaire.txt", "480 mégawatts"),
}


def verifier_reponses():
    print("\nRéponses des questions de validation dans le texte nettoyé :")
    manquantes = 0
    for question, (fichier, attendu) in REPONSES.items():
        chemin = CLEAN_DIR / (fichier + ".json")
        if not chemin.exists():
            print(f"  {question:<4} ??  {fichier} n'a pas été traité")
            manquantes += 1
            continue

        texte = json.loads(chemin.read_text(encoding="utf-8"))["texte"]
        trouve = attendu in texte
        manquantes += not trouve
        print(f"  {question:<4} {'OK' if trouve else 'ABSENT'}  \"{attendu}\" dans {fichier}")
    return manquantes


def main():
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    sources = charger_sources()
    erreurs = 0

    print(f"{'fichier':<55}{'format':<7}{'mots':>8}{'pages':>7}  état")
    print("-" * 85)
    for source in sources:
        try:
            document = traiter(source)
        except Exception as e:  # un document illisible ne doit pas arrêter les autres
            print(f"{source.fichier:<55}{source.format:<7}{'':>8}{'':>7}  ERREUR {type(e).__name__}: {e}")
            erreurs += 1
            continue

        sortie = CLEAN_DIR / (source.fichier + ".json")
        sortie.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
        nb_pages = len(document["pages"]) if "pages" in document else ""
        etat = "ok" if document["nb_mots"] >= MOTS_MIN else "peu de texte"
        print(f"{source.fichier:<55}{source.format:<7}{document['nb_mots']:>8}{nb_pages:>7}  {etat}")

    manquantes = verifier_reponses()
    print(f"\n{len(sources) - erreurs} document(s) écrit(s) dans {CLEAN_DIR}, {erreurs} erreur(s), {manquantes} réponse(s) introuvable(s).")
    return 1 if erreurs or manquantes else 0


if __name__ == "__main__":
    sys.exit(main())
