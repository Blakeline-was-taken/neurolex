"""
Étape 1 : contrôle du corpus (cohérence de sources.csv et état des fichiers de data/raw/).

python -m neurolex.corpus.check

Code de sortie : 0 si tout va bien (des avertissements sont possibles), 1 en cas d'erreur.
"""

import sys

from collections import Counter
from dataclasses import dataclass, field

from neurolex.common.paths import RAW_DIR
from neurolex.common.sources import FORMATS, SourcesError, load_sources
from neurolex.common.text import count_words
from neurolex.corpus.files import detect_format, preview_text, read_lock, sha256_file


# Le sujet demande entre 20 et 50 documents
MIN_DOCUMENTS = 20
MAX_DOCUMENTS = 50
# En dessous, on suppose un PDF scanné, une page générée en JavaScript ou une page vide
MIN_WORDS = 200


@dataclass
class Report:
    """Résultat du contrôle : erreurs, avertissements et une ligne par fichier."""

    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    rows: list = field(default_factory=list)  # (fichier, format, Ko, mots, état)

    @property
    def ok(self):
        return not self.errors


def check_composition(sources, report):
    """Vérifie les règles du sujet : 20 à 50 documents, formats variés."""
    count = len(sources)
    if not MIN_DOCUMENTS <= count <= MAX_DOCUMENTS:
        report.errors.append(f"{count} documents : le sujet en demande entre {MIN_DOCUMENTS} et {MAX_DOCUMENTS}")

    # Formats attendus mais absents du corpus
    present_formats = {source.format for source in sources}
    missing_formats = set(FORMATS) - present_formats
    if missing_formats:
        report.warnings.append(f"formats absents du corpus : {', '.join(sorted(missing_formats))}")


def check_file(source, lock, report):
    """Vérifie qu'un fichier de data/raw/ existe, a le bon format et contient du texte."""
    path = RAW_DIR / source.filename

    # Le fichier doit exister
    if not path.exists():
        report.errors.append(f"{source.filename} : absent (lancer python -m neurolex.corpus.download)")
        report.rows.append((source.filename, source.format, None, None, "absent"))
        return

    # Le fichier ne doit pas être vide
    size = path.stat().st_size
    if size == 0:
        report.errors.append(f"{source.filename} : fichier vide")
        report.rows.append((source.filename, source.format, 0, 0, "vide"))
        return

    # Son contenu doit correspondre au format déclaré
    real_format = detect_format(path.read_bytes())
    if real_format != source.format:
        report.errors.append(f"{source.filename} : contenu de type \"{real_format}\", attendu \"{source.format}\"")
        report.rows.append((source.filename, source.format, size // 1024, None, "mauvais format"))
        return

    # Extraction rapide du texte. Un fichier corrompu ne doit pas arrêter le contrôle des autres.
    try:
        text = preview_text(path, source.format)
    except Exception as error:
        report.errors.append(f"{source.filename} : illisible ({type(error).__name__}: {error})")
        report.rows.append((source.filename, source.format, size // 1024, None, "illisible"))
        return

    # Quantité de texte extraite : trop peu de mots signale un problème
    status = "ok"
    if text is None:
        # Format non lisible ici (pypdf absent)
        words = None
        status = "non vérifié"
        report.warnings.append(f"{source.filename} : texte non vérifié (installer pypdf : pip install -r requirements.txt)")
    else:
        words = count_words(text)
        if words < MIN_WORDS:
            status = "peu de texte"
            if source.format == "pdf":
                cause = "possible PDF scanné."
            elif source.format == "html":
                cause = "possible page générée en JavaScript ou page d'erreur."
            else:
                cause = "document presque vide ?"
            report.warnings.append(f"{source.filename} : seulement {words} mots extraits ({cause})")

    # On regarde si l'empreinte ne corresponds plus à celle inscrite dans le lock
    expected_checksum = lock.get(source.filename, {}).get("sha256")
    if expected_checksum and sha256_file(path) != expected_checksum:
        status = "modifié"
        report.warnings.append(f"{source.filename} : empreinte différente de corpus.lock.json (document mis à jour ?)")

    report.rows.append((source.filename, source.format, size // 1024, words, status))


def check_orphans(sources, report):
    """Signale les fichiers de data/raw/ qui ne sont pas dans sources.csv."""
    if not RAW_DIR.exists():
        return

    known_filenames = {source.filename for source in sources}
    for path in sorted(RAW_DIR.iterdir()):
        # Fichiers cachés (.gitkeep) et fichiers attendus : rien à signaler
        if path.name.startswith(".") or path.name in known_filenames:
            continue
        if path.name.endswith(".part"):
            report.warnings.append(f"{path.name} : téléchargement interrompu, à supprimer")
        else:
            report.warnings.append(f"{path.name} : présent dans data/raw mais pas dans sources.csv")


def run_checks():
    """Lance tous les contrôles et renvoie le rapport et la liste des sources."""
    report = Report()
    
    try: # Si sources.csv est invalide, inutile d'aller plus loin
        sources = load_sources()
    except SourcesError as error:
        report.errors += error.errors
        return report, []

    lock = read_lock()
    check_composition(sources, report)
    for source in sources:
        check_file(source, lock, report)
    check_orphans(sources, report)

    return report, sources


def print_report(report, sources):
    """Affiche le tableau des fichiers, les statistiques, puis les avertissements et erreurs."""

    # Tableau : une ligne par fichier
    if report.rows:
        print(f"{'fichier':<55}{'format':<7}{'Ko':>8}{'mots':>9}  état")
        print("-" * 90)
        for filename, file_format, size_kb, words, status in report.rows:
            size_text = "" if size_kb is None else str(size_kb)
            words_text = "" if words is None else str(words)
            print(f"{filename:<55}{file_format:<7}{size_text:>8}{words_text:>9}  {status}")
        print()

    # Statistiques : répartition par format et par filière
    if sources:
        formats = Counter(source.format for source in sources)
        sectors = Counter(source.sector for source in sources)

        format_parts = []
        for name, count in sorted(formats.items()):
            format_parts.append(f"{name} {count}")
        sector_parts = []
        for name, count in sectors.most_common():
            sector_parts.append(f"{name} {count}")

        print(f"{len(sources)} documents")
        print("  par format  : " + ", ".join(format_parts))
        print("  par filière : " + ", ".join(sector_parts))

        # Total des mots extraits.
        total_words = 0
        for row in report.rows:
            if row[3]:
                total_words += row[3]
        # On remplace le séparateur de milliers par un espace.
        if total_words:
            formatted = f"{total_words:,}".replace(",", " ")
            print(f"  mots extraits (aperçu, 5 premières pages des PDF) : {formatted}")
        print()

    # Avertissements et erreurs
    for warning in report.warnings:
        print(f"AVERTISSEMENT  {warning}")
    for error in report.errors:
        print(f"ERREUR         {error}")

    if report.ok:
        print("\nCorpus OK.")
    else:
        print(f"\n{len(report.errors)} erreur(s).")


def main():
    report, sources = run_checks()
    print_report(report, sources)
    if report.ok:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
