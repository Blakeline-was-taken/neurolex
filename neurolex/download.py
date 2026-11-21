import os
import sys
import time
import urllib.error
import urllib.request

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import quote
from neurolex.corpus import (
    LOCK_FILE,
    RAW_DIR,
    SOURCES_CSV,
    Source,
    SourcesError,
    charger_sources,
    detecter_format,
    ecrire_lock,
    lire_lock,
    sha256,
    sha256_fichier,
)

try:
    # truststore fait vérifier les certificats par le système d'exploitation au lieu de la liste interne de Python.
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

# On renseigne User-Agent par conformité avec Wikipédia
USER_AGENT = "NeuroLexRAG"
# Garde-fou contre un lien qui pointerait vers une archive géante
TAILLE_MAX = 200 * 1024 * 1024  # 200 Mo
# Une vraie page d'article fait plusieurs dizaines de Ko. Une page HTML de moins de 2 Ko est presque toujours une redirection en JavaScript ou une page anti-robots.
TAILLE_MIN_HTML = 2048
# Codes d'erreurs passagères que l'on peut ignorer en essayant plusieurs fois
CODES_A_RETENTER = {429, 500, 502, 503, 504}


@dataclass
class Resultat:
    source: Source
    statut: str  # "telecharge", "deja_present", "echec", "prevu"
    message: str = ""
    empreinte: str | None = None
    octets: int = 0
    change: bool = False  # le contenu diffère de celui noté dans corpus.lock.json


class ErreurTelechargement(Exception):
    pass


def normaliser_url(url):
    """Encode les caractères non ASCII sans réencoder les %XX déjà présents."""
    return quote(url, safe=":/?#[]@!$&'()*+,;=%~")


def recuperer(url, timeout, essais, pause):
    """GET avec quelques nouvelles tentatives sur les erreurs passagères."""
    requete = urllib.request.Request(normaliser_url(url), headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    derniere_erreur: Exception | None = None
    for tentative in range(1, essais + 1):
        try:
            with urllib.request.urlopen(requete, timeout=timeout) as reponse:
                donnees = reponse.read(TAILLE_MAX + 1)
            if len(donnees) > TAILLE_MAX:
                raise ErreurTelechargement(f"fichier trop gros (> {TAILLE_MAX // 2**20} Mo)")
            return donnees
        except urllib.error.HTTPError as e:
            if e.code not in CODES_A_RETENTER:
                raise ErreurTelechargement(f"HTTP {e.code} {e.reason}") from e
            derniere_erreur = e
        except urllib.error.URLError as e:
            if "CERTIFICATE_VERIFY_FAILED" in str(e.reason):
                # Inutile de réessayer, le résultat sera le même.
                raise ErreurTelechargement("certificat du serveur non vérifiable par Python (installer truststore : pip install -r requirements.txt)") from e
            derniere_erreur = e
        except (TimeoutError, ConnectionError) as e:
            derniere_erreur = e
        if tentative < essais:
            time.sleep(pause * 2 ** (tentative - 1))  # 1 s, 2 s, 4 s...
    raise ErreurTelechargement(f"échec après {essais} tentatives : {derniere_erreur}")


def ecrire_atomique(chemin, donnees):
    """Écrit dans un fichier temporaire puis le renomme : jamais de fichier à moitié écrit."""
    temporaire = chemin.with_name(chemin.name + ".part")
    temporaire.write_bytes(donnees)
    os.replace(temporaire, chemin)


def traiter(source, dossier, lock, force, timeout, essais, pause):
    cible = dossier / source.fichier
    empreinte_connue = lock.get(source.fichier, {}).get("sha256")

    if cible.exists() and not force:
        empreinte = sha256_fichier(cible)
        res = Resultat(source, "deja_present", empreinte=empreinte, octets=cible.stat().st_size)
        if empreinte_connue and empreinte != empreinte_connue:
            res.change = True
            res.message = "empreinte différente de corpus.lock.json"
        return res

    try:
        donnees = recuperer(source.url, timeout, essais, pause)
    except ErreurTelechargement as e:
        return Resultat(source, "echec", str(e))

    if not donnees:
        return Resultat(source, "echec", "réponse vide")
    format_reel = detecter_format(donnees)
    if format_reel != source.format:
        # Généralement une page HTML d'erreur ou de consentement à la place d'un PDF.
        return Resultat(source, "echec", f"format reçu \"{format_reel}\" au lieu de \"{source.format}\"")
    if source.format == "html" and len(donnees) < TAILLE_MIN_HTML:
        return Resultat(source, "echec", f"page HTML de {len(donnees)} octets seulement (redirection ou page anti-robots ?)")

    ecrire_atomique(cible, donnees)
    empreinte = sha256(donnees)
    res = Resultat(source, "telecharge", empreinte=empreinte, octets=len(donnees))
    if empreinte_connue and empreinte != empreinte_connue:
        res.change = True
        res.message = "le document a changé depuis le dernier téléchargement"
    return res


def telecharger_corpus(sources, dossier = RAW_DIR, lock_path = LOCK_FILE, force = False, workers = 4,
                       timeout = 60, essais = 3, pause = 1.0, afficher = print, noms_valides = None):
    """Télécharge sources et met à jour le lock."""
    dossier.mkdir(parents=True, exist_ok=True)
    lock = lire_lock(lock_path)

    # On va utiliser des threads sinon ça va être très long
    with ThreadPoolExecutor(max_workers=workers) as pool:
        resultats = list(pool.map(lambda s: traiter(s, dossier, lock, force, timeout, essais, pause), sources))

    for r in resultats:
        icone = {"telecharge": "OK  ", "deja_present": "--  ", "echec": "ERR "}[r.statut]
        detail = f"{r.octets / 1024:8.0f} Ko" if r.octets else ""
        note = f"  ({r.message})" if r.message else ""
        afficher(f"{icone}{r.source.fichier:<55}{detail}{note}")

    # Mise à jour du lock pour les fichiers déjà présents
    aujourd_hui = date.today().isoformat()
    for r in resultats:
        if r.statut == "telecharge" or (r.statut == "deja_present" and r.source.fichier not in lock):
            lock[r.source.fichier] = {
                "url": r.source.url,
                "sha256": r.empreinte,
                "octets": r.octets,
                "telecharge_le": aujourd_hui,
            }
    if noms_valides is None:
        noms_valides = {s.fichier for s in sources}
    lock = {nom: e for nom, e in lock.items() if nom in noms_valides}
    ecrire_lock(lock, lock_path)
    return resultats


def main() -> int:
    try:
        sources = charger_sources(SOURCES_CSV)
    except SourcesError as e:
        print(f"{SOURCES_CSV} contient des erreurs :", file=sys.stderr)
        for err in e.erreurs:
            print(f"  - {err}", file=sys.stderr)
        return 2
    print(f"{len(sources)} documents -> {RAW_DIR}\n")

    resultats = telecharger_corpus(sources, RAW_DIR, LOCK_FILE, noms_valides={s.fichier for s in sources})
    n = {k: sum(r.statut == k for r in resultats) for k in ("telecharge", "deja_present", "echec")}
    
    print(
        f"\n{n['telecharge']} téléchargé(s),",
        f"{n['deja_present']} déjà présent(s),",
        f"{n['echec']} échec(s),", 
        f"{sum(r.change for r in resultats)} document(s) modifié(s) depuis le lock."
    )
    if n["echec"]:
        print("Pour les échecs : vérifier l'URL dans un navigateur, puis corriger sources.csv.")
    return bool(n["echec"])


if __name__ == "__main__":
    sys.exit(main())
