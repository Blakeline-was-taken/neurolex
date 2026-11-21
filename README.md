# NeuroLex RAG : les énergies renouvelables en France

Assistant 100% local qui répond à des questions sur les énergies renouvelables en France à partir d'un corpus de documents publics, en citant ses sources.

Projet individuel de M1 Informatique. Le détail des choix techniques et leur justification est dans [`docs/rapport.md`](docs/rapport.md).

## Thématique

> Les énergies renouvelables en France : état du parc et de la production (données 2024) et objectifs fixés par la troisième programmation pluriannuelle de l'énergie (PPE 3, horizon 2030-2035).

Corpus : 25 documents (9 PDF, 9 HTML, 3 DOCX, 4 TXT) listés dans [`sources.csv`](sources.csv).

## Installation

Python 3.10 ou plus récent.

```bash
pip install -r requirements.txt
```

## Utilisation

### Étape 1 : récupérer et contrôler le corpus

Les documents ne sont pas dans le dépôt Git. On les télécharge à partir de `sources.csv`. Toutes les commandes se lancent depuis la racine du projet (le dossier qui contient `sources.csv`) :

```bash
python -m neurolex.download
python -m neurolex.check
```

Le premier téléchargement crée `corpus.lock.json` (empreinte SHA-256 de chaque document). Ce fichier est versionné pour savoir si un éditeur a modifié un document depuis.

### Étape 2 : extraire et nettoyer le texte

```bash
python -m neurolex.parse
```

Crée un fichier JSON par document dans `data/clean/` (texte nettoyé et métadonnées), puis vérifie que la réponse de chaque question de validation est toujours présente dans le texte nettoyé.

## Structure

```
neurolex-rag/
├── neurolex/           # package Python contenant le code du projet
│   ├── corpus.py       #   fonctions partagées
│   ├── download.py     #   téléchargement du corpus
│   ├── check.py        #   contrôle du corpus
│   └── parse.py        #   extraction et nettoyage du texte
├── docs/rapport.md     # rapport de projet
├── data/raw/           # documents bruts (non versionnés)
├── data/clean/         # un JSON par document nettoyé (non versionné)
├── sources.csv         # référence du corpus
├── corpus.lock.json    # empreintes
├── questions.md        # questions de validation
├── requirements.txt    # librairies requises à l'exécution du code
└── .gitignore          # permets d'ignorer les pycache et surtout les données téléchargées
```

## Avancement

- [x] Étape 1 : cadrage, corpus, téléchargement reproductible
- [x] Étape 2 : parsing et prétraitement
- [ ] Étape 3 : chunking et embeddings
- [ ] Étape 4 : base vectorielle et API REST
- [ ] Étape 5 : recherche sémantique et RAG
- [ ] Étape 6 : interface web
- [ ] Étape 7 : dataviz
- [ ] Étape 8 : finalisation

## Licences des documents

Les documents restent la propriété de leurs éditeurs (colonne `licence` de `sources.csv`).
