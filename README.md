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
python -m neurolex.corpus.download
python -m neurolex.corpus.check
```

Le premier téléchargement crée `corpus.lock.json` (empreinte SHA-256 de chaque document). Ce fichier est versionné pour savoir si un éditeur a modifié un document depuis.

### Étape 2 : extraire et nettoyer le texte

```bash
python -m neurolex.preprocessing.parse
```

Crée un fichier JSON par document dans `data/clean/` (texte nettoyé et métadonnées), puis vérifie que la réponse de chaque question de validation est toujours présente dans le texte nettoyé.

### Étape 3 : découper en passages et vectoriser

```bash
python -m neurolex.embedding.compare
python -m neurolex.embedding.chunk
```

`python -m neurolex.embedding.compare` compare les tailles de passages et les modèles sur les 10 questions, ce qui peut être long
`python -m neurolex.embedding.chunk` découpe et vectorise avec la configuration retenue, et écrit `data/vectors/chunks.json` (les passages et leurs métadonnées) et `data/vectors/vectors.npy` (un vecteur par passage, dans le même ordre).

Le premier lancement télécharge les modèles d'embedding depuis Hugging Face (quelques centaines de Mo chacun), puis tout tourne en local.

### Étape 4 : base vectorielle et API REST

```bash
python -m neurolex.retrieval.index
python -m neurolex.retrieval.evaluate
uvicorn neurolex.api.app:app --reload
```

`python -m neurolex.retrieval.index` range les passages et les vecteurs de `data/vectors/` dans la base Chroma (`data/chroma/`).
`python -m neurolex.retrieval.evaluate` pose les questions de validation à la base et compare les rangs à ceux de l'étape 3.
`uvicorn neurolex.api.app:app --reload` lance l'API sur `http://127.0.0.1:8000`. La page `http://127.0.0.1:8000/docs` permet de tester chaque route depuis le navigateur :

- `POST /index` : remplit la base (avec `{"rebuild": true}`, relance d'abord tout le pipeline)
- `GET /stats` : contenu de la base
- `POST /search` : passages les plus proches d'une question, par exemple `{"question": "Quelle est la puissance de l'usine de la Rance ?", "k": 5}`

### Étape 5 : recherche sémantique et RAG

Le LLM tourne en local avec [Ollama](https://ollama.com/download). Une fois Ollama installé, télécharger les modèles (une seule fois) :

```bash
ollama pull gemma3:4b
ollama pull ministral-3:8b
```

Puis, Ollama lancé (il tourne en arrière-plan après l'installation) :

```bash
python -m neurolex.rag.evaluate
uvicorn neurolex.api.app:app --reload
```

`python -m neurolex.rag.evaluate` compare les réglages du contexte, puis fait répondre chaque modèle aux questions de validation, ce qui peut prendre plusieurs minutes. Les réponses sont enregistrées dans `data/rag/evaluation.json`.

### Étape 6 : interface web

Avec l'API lancée (`uvicorn neurolex.api.app:app --reload`) et Ollama en marche, ouvrir `http://127.0.0.1:8000` dans le navigateur. Chaque réponse affiche ses sources (fichier, page, extrait), et un panneau permet de régler le nombre de passages, de filtrer par filière ou par document, et de choisir le modèle.

### Étape 7 : dataviz

L'onglet "Analyse" de l'interface affiche des graphiques sur le corpus :
- Composition par format et par filière,
- Volume des documents
- Taille des passages
- Mots-clés par document
- Carte des passages (projection des vecteurs par ACP)
Un clic sur un document revient à la conversation avec ce document comme filtre.

Les indicateurs peuvent aussi être calculés en ligne de commande :

```bash
python -m neurolex.analytics.indicators
```

Le résumé s'affiche et les indicateurs sont enregistrés dans `data/analytics/indicators.json`. L'API les renvoie à la route `GET /analytics`.

## Structure

```
neurolex-rag/
├── neurolex/           # package Python contenant le code du projet
│   ├── common/         #   partagé : chemins, lecture de sources.csv et de questions.csv
│   ├── corpus/         #   étape 1 : téléchargement et contrôle du corpus
│   ├── preprocessing/  #   étape 2 : extraction et nettoyage du texte
│   ├── embedding/      #   étape 3 : découpage en passages, vectorisation, comparaison
│   ├── retrieval/      #   étape 4 : base vectorielle Chroma, indexation, évaluation
│   ├── rag/            #   étape 5 : LLM local, pipeline RAG, évaluation des réponses
│   ├── analytics/      #   étape 7 : indicateurs sur le corpus
│   ├── api/            #   étapes 4 à 7 : API REST FastAPI
│   └── web/            #   étapes 6 et 7 : interface web (HTML, CSS, JavaScript)
├── docs/rapport.md     # rapport de projet
├── data/raw/           # documents bruts (non versionnés)
├── data/clean/         # un JSON par document nettoyé (non versionné)
├── data/vectors/       # passages, vecteurs et résultats de comparaison (non versionnés)
├── data/chroma/        # base vectorielle (non versionnée)
├── data/rag/           # réponses de l'évaluation du RAG (non versionnées)
├── data/analytics/     # indicateurs sur le corpus (non versionnés)
├── sources.csv         # référence du corpus
├── corpus.lock.json    # empreintes
├── questions.csv       # questions de validation (lues par les scripts)
├── questions.md        # les mêmes questions, en version lisible
├── requirements.txt    # librairies requises à l'exécution du code
└── .gitignore          # permets d'ignorer les pycache et surtout les données téléchargées
```

## Avancement

- [x] Étape 1 : cadrage, corpus, téléchargement reproductible
- [x] Étape 2 : parsing et prétraitement
- [x] Étape 3 : chunking et embeddings
- [x] Étape 4 : base vectorielle et API REST
- [x] Étape 5 : recherche sémantique et RAG
- [x] Étape 6 : interface web
- [x] Étape 7 : dataviz
- [ ] Étape 8 : finalisation

## Licences des documents

Les documents restent la propriété de leurs éditeurs (colonne `license` de `sources.csv`).
