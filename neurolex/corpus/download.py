"""
Étape 1 : téléchargement du corpus décrit dans sources.csv vers data/raw/.

python -m neurolex.corpus.download

Les documents ne sont pas versionnés : ce script permet de reconstruire le dossier data/raw/ à l'identique à partir de sources.csv.
Les empreintes SHA-256 sont notées dans corpus.lock.json (versionné), ce qui permet de savoir si un document a changé chez son éditeur depuis le dernier téléchargement.
"""

import os
import sys
import time
import urllib.error
import urllib.request

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from urllib.parse import quote

from neurolex.common.paths import RAW_DIR, SOURCES_CSV
from neurolex.common.sources import Source, SourcesError, load_sources
from neurolex.corpus.files import detect_format, read_lock, sha256, sha256_file, write_lock

# truststore fait vérifier les certificats HTTPS par le système d'exploitation au lieu de la liste interne de Python.
# Le système sait compléter une chaîne de certificats incomplète comme un navigateur. La vérification reste active.
try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass


# Wikipédia demande que les robots s'identifient avec un User-Agent explicite
USER_AGENT = "NeuroLexRAG"
# Garde-fou contre un lien qui pointerait vers une archive géante
MAX_SIZE = 200 * 1024 * 1024  # 200 Mo
# Une vraie page d'article fait plusieurs dizaines de Ko.
# Une page HTML de moins de 2 Ko est presque toujours une redirection en JavaScript ou une page anti-robots.
MIN_HTML_SIZE = 2048
# Codes HTTP d'erreurs passagères pour lesquels on peut juste réessayer
RETRY_CODES = {429, 500, 502, 503, 504}
# Réglages du téléchargement
WORKERS = 4   # téléchargements simultanés
TIMEOUT = 60  # secondes avant d'abandonner une requête
ATTEMPTS = 3  # nombre de tentatives pour une erreur passagère
PAUSE = 1.0   # attente avant la 2e tentative, doublée à chaque fois (1 s, 2 s...)


@dataclass
class Result:
    """Résultat du traitement d'un document."""

    source: Source                  # source du document
    status: str                     # "downloaded", "already_present" ou "failed"
    message: str = ""               # message d'erreur éventuel
    checksum: str | None = None     # empreinte SHA-256 du fichier
    size: int = 0                   # taille en octets
    changed: bool = False           # le contenu diffère de celui noté dans corpus.lock.json


class DownloadError(Exception):
    """Échec définitif du téléchargement d'un document."""


# ---------------------------------------------------------------------------
# Téléchargement d'un fichier
# ---------------------------------------------------------------------------

def normalize_url(url):
    """Encode les caractères non ASCII d'une URL sans réencoder les %XX déjà présents."""
    return quote(url, safe=":/?#[]@!$&'()*+,;=%~")


def fetch(url):
    """
    Télécharge une URL et renvoie son contenu (bytes).

    Réessaie plusieurs fois en cas d'erreur passagère. Lève une DownloadError en cas d'échec.
    """
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    request = urllib.request.Request(normalize_url(url), headers=headers)
    last_error = None

    for attempt in range(1, ATTEMPTS + 1):
        try:
            # On lit au plus MAX_SIZE + 1 octets. Si on en reçoit plus, c'est trop gros
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                data = response.read(MAX_SIZE + 1)
            if len(data) > MAX_SIZE:
                raise DownloadError(f"fichier trop gros (> {MAX_SIZE // 2**20} Mo)")
            return data

        except urllib.error.HTTPError as error:
            # Erreur HTTP définitive, inutile de réessayer
            if error.code not in RETRY_CODES:
                raise DownloadError(f"HTTP {error.code} {error.reason}") from error
            last_error = error

        except urllib.error.URLError as error:
            # Certificat invalide, réessayer donnerait le même résultat
            if "CERTIFICATE_VERIFY_FAILED" in str(error.reason):
                raise DownloadError("certificat du serveur non vérifiable par Python (installer truststore : pip install -r requirements.txt)") from error
            last_error = error

        except (TimeoutError, ConnectionError) as error:
            last_error = error

        # Erreur passagère : on attend avant de réessayer, deux fois plus à chaque fois
        if attempt < ATTEMPTS:
            time.sleep(PAUSE * 2 ** (attempt - 1))

    raise DownloadError(f"échec après {ATTEMPTS} tentatives : {last_error}")


def write_atomic(path, data):
    """
    Écrit un fichier sans risque de le laisser à moitié écrit.

    On écrit d'abord un fichier temporaire "xxx.part", puis on le renomme.
    Ainsi, un téléchargement interrompu est facilement détectable grâce à l'extension.
    """
    temporary = path.with_name(path.name + ".part")
    temporary.write_bytes(data)
    os.replace(temporary, path)


def process_source(source, lock):
    """Télécharge un document s'il manque, le vérifie et l'écrit dans data/raw/."""
    target = RAW_DIR / source.filename
    known_checksum = lock.get(source.filename, {}).get("sha256")

    # Document déjà présent, on vérifie seulement son empreinte
    if target.exists():
        checksum = sha256_file(target)
        result = Result(source, "already_present", checksum=checksum, size=target.stat().st_size)
        if known_checksum and checksum != known_checksum:
            result.changed = True
            result.message = "empreinte différente de corpus.lock.json"
        return result

    # Téléchargement
    try:
        data = fetch(source.url)
    except DownloadError as error:
        return Result(source, "failed", str(error))

    # Vérifications du contenu reçu, avant d'écrire quoi que ce soit sur le disque
    if not data:
        return Result(source, "failed", "réponse vide")

    real_format = detect_format(data)
    if real_format != source.format:
        # Généralement une page HTML d'erreur ou de consentement à la place d'un PDF
        return Result(source, "failed", f"format reçu \"{real_format}\" au lieu de \"{source.format}\"")

    if source.format == "html" and len(data) < MIN_HTML_SIZE:
        return Result(source, "failed", f"page HTML de {len(data)} octets seulement (redirection ou page anti-robots ?)",)

    # Écriture, puis comparaison avec l'empreinte connue
    write_atomic(target, data)
    checksum = sha256(data)
    result = Result(source, "downloaded", checksum=checksum, size=len(data))
    if known_checksum and checksum != known_checksum:
        result.changed = True
        result.message = "le document a changé depuis le dernier téléchargement"
    return result


# ---------------------------------------------------------------------------
# Téléchargement du corpus
# ---------------------------------------------------------------------------

def download_corpus(sources):
    """Télécharge tous les documents de `sources`, affiche le bilan et met à jour le lock."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    lock = read_lock()

    # Téléchargements en parallèle : beaucoup plus rapide qu'un par un.
    # pool.map renvoie les résultats dans le même ordre que `sources`.
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(lambda source: process_source(source, lock), sources))

    # Affichage d'une ligne par document
    labels = {"downloaded": "OK  ", "already_present": "--  ", "failed": "ERR "}
    for result in results:
        size = ""
        if result.size:
            size = f"{result.size / 1024:8.0f} Ko"
        note = ""
        if result.message:
            note = f"  ({result.message})"
        print(f"{labels[result.status]}{result.source.filename:<55}{size}{note}")

    # Mise à jour du lock : documents téléchargés, et documents présents mais pas encore notés
    today = date.today().isoformat()
    for result in results:
        is_new = result.status == "downloaded"
        is_unknown = result.status == "already_present" and result.source.filename not in lock
        if is_new or is_unknown:
            lock[result.source.filename] = {
                "url": result.source.url,
                "sha256": result.checksum,
                "size_bytes": result.size,
                "downloaded_on": today,
            }

    # On retire du lock les documents qui ne sont plus dans sources.csv
    current_filenames = {source.filename for source in sources}
    cleaned_lock = {}
    for filename, entry in lock.items():
        if filename in current_filenames:
            cleaned_lock[filename] = entry
    write_lock(cleaned_lock)

    return results


def main():
    # Lecture de sources.csv : on s'arrête s'il contient des erreurs
    try:
        sources = load_sources(SOURCES_CSV)
    except SourcesError as error:
        print(f"{SOURCES_CSV} contient des erreurs :", file=sys.stderr)
        for message in error.errors:
            print(f"  - {message}", file=sys.stderr)
        return 2

    print(f"{len(sources)} documents -> {RAW_DIR}\n")
    results = download_corpus(sources)

    # Bilan
    downloaded = sum(1 for r in results if r.status == "downloaded")
    already_present = sum(1 for r in results if r.status == "already_present")
    failed = sum(1 for r in results if r.status == "failed")
    changed = sum(1 for r in results if r.changed)
    print(
        f"\n{downloaded} téléchargé(s), {already_present} déjà présent(s), {failed} échec(s), "
        f"{changed} document(s) modifié(s) depuis le lock."
    )
    if failed:
        print("Pour les échecs : vérifier l'URL dans un navigateur, puis corriger sources.csv.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
