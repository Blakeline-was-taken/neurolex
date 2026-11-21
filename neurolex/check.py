import argparse
import sys

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from neurolex.corpus import (
    FORMATS,
    LOCK_FILE,
    RAW_DIR,
    SOURCES_CSV,
    Source,
    SourcesError,
    charger_sources,
    compter_mots,
    detecter_format,
    lire_lock,
    sha256_fichier,
    texte_apercu,
)

NB_MIN, NB_MAX = 20, 50
MOTS_MIN = 200  # en dessous, on suppose un PDF scanné, une page générée en JavaScript ou une page vide


@dataclass
class Rapport:
    erreurs: list = field(default_factory=list)
    avertissements: list = field(default_factory=list)
    lignes: list = field(default_factory=list)  # (fichier, format, Ko, mots, etat)

    @property
    def ok(self):
        return not self.erreurs


def controler_composition(sources: list[Source], rapport: Rapport) -> None:
    """20 à 50 documents, formats variés"""
    n = len(sources)
    if not NB_MIN <= n <= NB_MAX:
        rapport.erreurs.append(f"{n} documents : le sujet en demande entre {NB_MIN} et {NB_MAX}")
    manquants = set(FORMATS) - {s.format for s in sources}
    if manquants:
        rapport.avertissements.append(f"formats absents du corpus : {', '.join(sorted(manquants))}")


def controler_fichier(source, dossier, lock, rapport):
    """Vérifie que le fichier est conforme."""
    chemin = dossier / source.fichier
    
    # Si le fichier n'existe pas
    if not chemin.exists():
        rapport.erreurs.append(f"{source.fichier} : absent (lancer python -m neurolex.download)")
        rapport.lignes.append((source.fichier, source.format, None, None, "absent"))
        return
    
    taille = chemin.stat().st_size

    # Si la taille du fichier est nulle
    if taille == 0:
        rapport.erreurs.append(f"{source.fichier} : fichier vide")
        rapport.lignes.append((source.fichier, source.format, 0, 0, "vide"))
        return

    # Fichier entier : un .docx est une archive zip dont l'index est à la fin
    format_reel = detecter_format(chemin.read_bytes())
    if format_reel != source.format:
        rapport.erreurs.append(f"{source.fichier} : contenu de type \"{format_reel}\", attendu \"{source.format}\"")
        rapport.lignes.append((source.fichier, source.format, taille // 1024, None, "mauvais format"))
        return

    etat = "ok"
    try:
        texte = texte_apercu(chemin, source.format)
    except Exception as e:  # un fichier corrompu ne doit pas arrêter le contrôle des autres
        rapport.erreurs.append(f"{source.fichier} : illisible ({type(e).__name__}: {e})")
        rapport.lignes.append((source.fichier, source.format, taille // 1024, None, "illisible"))
        return

    # Si le texte n'a pas pu être lu
    if texte is None:
        mots = None
        etat = "non vérifié"
        rapport.avertissements.append(f"{source.fichier} : texte non vérifié (installer pypdf : pip install -r requirements.txt)")
    else:
        mots = compter_mots(texte)
        # Si le nombre de mots est faible
        if mots < MOTS_MIN:
            etat = "peu de texte"
            cause = {
                "pdf": "possible PDF scanné.",
                "html": "possible page générée en JavaScript ou page d'erreur.",
            }.get(source.format, "document presque vide ?")
            rapport.avertissements.append(f"{source.fichier} : seulement {mots} mots extraits ({cause})")

    # Si l'empreinte du fichier a changé de celle inscrite dans le lock
    attendu = lock.get(source.fichier, {}).get("sha256")
    if attendu and sha256_fichier(chemin) != attendu:
        etat = "modifié"
        rapport.avertissements.append(f"{source.fichier} : empreinte différente de corpus.lock.json (document mis à jour ?)")
    
    rapport.lignes.append((source.fichier, source.format, taille // 1024, mots, etat))


def controler_orphelins(sources, dossier, rapport):
    """Permets de vérifier que chaque fichier est bien présent à la fois dans sources et dans data/raw."""
    connus = {s.fichier for s in sources}
    if not dossier.exists():
        return
    for chemin in sorted(dossier.iterdir()):
        if chemin.name.startswith(".") or chemin.name in connus:
            continue
        if chemin.name.endswith(".part"):
            rapport.avertissements.append(f"{chemin.name} : téléchargement interrompu, à supprimer")
        else:
            rapport.avertissements.append(f"{chemin.name} : présent dans data/raw mais pas dans sources.csv")


def controler(sources_csv = SOURCES_CSV, dossier = RAW_DIR, lock_path = LOCK_FILE):
    rapport = Rapport()
    try:
        sources = charger_sources(sources_csv)
    except SourcesError as e:
        rapport.erreurs += e.erreurs
        return rapport, []
    
    controler_composition(sources, rapport)
    for s in sources:
        controler_fichier(s, dossier, lire_lock(lock_path), rapport)
    controler_orphelins(sources, dossier, rapport)
    
    return rapport, sources


def afficher(rapport: Rapport, sources: list[Source]) -> None:
    if rapport.lignes:
        print(f"{'fichier':<55}{'format':<7}{'Ko':>8}{'mots':>9}  état")
        print("-" * 90)
        for fichier, fmt, ko, mots, etat in rapport.lignes:
            ko_txt = "" if ko is None else str(ko)
            mots_txt = "" if mots is None else str(mots)
            print(f"{fichier:<55}{fmt:<7}{ko_txt:>8}{mots_txt:>9}  {etat}")
        print()

    if sources:
        formats = Counter(s.format for s in sources)
        filieres = Counter(s.filiere for s in sources)
        print(f"{len(sources)} documents")
        print("  par format  : " + ", ".join(f"{k} {v}" for k, v in sorted(formats.items())))
        print("  par filière : " + ", ".join(f"{k} {v}" for k, v in filieres.most_common()))
        
        total_mots = sum(m for _, _, _, m, _ in rapport.lignes if m)
        if total_mots:
            nombre = f"{total_mots:,}".replace(",", " ")
            print(f"  mots extraits (aperçu, 5 premières pages des PDF) : {nombre}")
        print()

    for a in rapport.avertissements:
        print(f"AVERTISSEMENT  {a}")
    for e in rapport.erreurs:
        print(f"ERREUR         {e}")

    print("\nCorpus OK." if rapport.ok else f"\n{len(rapport.erreurs)} erreur(s).")


def main() -> int:
    rapport, sources = controler()
    afficher(rapport, sources)
    return 0 if rapport.ok else 1


if __name__ == "__main__":
    sys.exit(main())
