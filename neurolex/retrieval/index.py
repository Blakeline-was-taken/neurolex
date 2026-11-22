"""
Étape 4 : indexation du corpus dans la base vectorielle.

python -m neurolex.retrieval.index

Range dans la base Chroma (data/chroma/) les passages et les vecteurs de data/vectors/, puis affiche le contenu de la base.
Fait la même chose que la route POST /index de l'API, sans avoir à lancer le serveur.
"""

import sys
import time

from neurolex.common.paths import CHROMA_DIR
from neurolex.retrieval.store import VectorStore


def main():
    store = VectorStore()

    # Indexation (on mesure sa durée)
    print(f"Indexation des passages dans la base Chroma ({CHROMA_DIR})...")
    start = time.perf_counter()
    count = store.index()
    duration = time.perf_counter() - start
    print(f"{count} passages indexés en {duration:.1f} s\n")

    # Contenu de la base
    stats = store.stats()
    print(f"Modèle : {stats['model']} ({stats['dimension']} dimensions)")
    print(f"Passages de {stats['chunk_size']} caractères, chevauchement de {stats['chunk_overlap']}")
    print("Passages par filière :")
    for sector, sector_count in stats["by_sector"].items():
        print(f"  {sector_count:>5}  {sector}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
