# NeuroLex RAG : les énergies renouvelables en France

Assistant 100 % local qui répond à des questions sur les énergies renouvelables en France à partir d'un corpus de documents publics, en citant ses sources (fichier et page).

Projet individuel de M1 Informatique. Le détail des choix techniques et leur justification, étape par étape, est dans le rapport : [`docs/rapport.md`](docs/rapport.md).

![Interface de NeuroLex](docs/interface.png)

## Présentation

### Thématique

> Les énergies renouvelables en France. État du parc et de la production (données 2024) et objectifs fixés par la troisième programmation pluriannuelle de l'énergie (PPE 3, horizon 2030-2035).

### Corpus

25 documents publics (9 PDF, 9 HTML, 4 TXT, 3 DOCX) du ministère de la Transition écologique, du SDES, de RTE, du Syndicat des énergies renouvelables, de l'Autorité environnementale et de Wikipédia. Ils sont listés dans [`sources.csv`](sources.csv), avec leur adresse, leur éditeur et leur licence. Les documents ne sont pas dans le dépôt, un script les télécharge.

### Objectif

Poser une question en langage naturel, par exemple "Quelle est la puissance installée de l'usine marémotrice de la Rance ?", et obtenir une réponse rédigée par un LLM local à partir des passages du corpus, avec les sources citées. Un onglet "Analyse" donne une vue d'ensemble du corpus en graphiques.

## Architecture

```mermaid
flowchart LR
    A[sources.csv] --> B[Téléchargement<br>corpus/]
    B --> C[Extraction et nettoyage<br>preprocessing/]
    C --> D[Découpage et vectorisation<br>embedding/]
    D --> E[(Base vectorielle<br>Chroma)]
    E --> F[API REST<br>FastAPI]
    G[LLM local<br>Ollama] --> F
    F --> H[Interface web<br>conversation + analyse]
```

| Brique | Outil | Pourquoi |
|---|---|---|
| Téléchargement | `urllib` (bibliothèque standard) | une requête par document, avec vérification du format réel et empreinte SHA-256 |
| Extraction | pypdf, BeautifulSoup, python-docx | pypdf respecte l'ordre de lecture des PDF en colonnes (convertisseur maison pour le wikitexte) |
| Découpage | code maison | passages d'environ 800 caractères, coupés entre deux phrases, avec 150 caractères de chevauchement |
| Embeddings | `intfloat/multilingual-e5-small` (sentence-transformers) | multilingue, léger (384 dimensions), meilleur résultat de la comparaison sur nos questions |
| Base vectorielle | Chroma | embarquée (aucun serveur), persistante sur disque, filtres sur les métadonnées |
| API | FastAPI + Uvicorn | validation automatique des requêtes, documentation interactive sur `/docs` |
| LLM | `gemma3:4b` avec Ollama | répond aussi bien que `ministral-3:8b` sur nos questions, deux fois et demie plus vite, et tient en grande partie dans 4 Go de mémoire graphique |
| Interface et graphiques | HTML, CSS, JavaScript, SVG | servie par l'API elle-même, aucune dépendance ni second serveur |

## Installation

Ce guide est fait pour Windows (PowerShell). Les commandes Linux et macOS sont indiquées quand elles diffèrent.

**Prérequis :** Python 3.10 ou plus récent, Git, et environ 8 Go d'espace disque (modèles compris).

### 1. Récupérer le projet

```powershell
git clone https://github.com/Blakeline-was-taken/neurolex.git
cd neurolex
```

### 2. Créer un environnement virtuel et installer les bibliothèques

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Sous Linux et macOS, l'activation se fait avec `source .venv/bin/activate`.
Si PowerShell refuse d'exécuter `Activate.ps1`, autoriser les scripts pour l'utilisateur courant : `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### 3. Installer Ollama et le modèle de langage

Installer Ollama depuis [ollama.com/download](https://ollama.com/download) (ou `winget install --id Ollama.Ollama`). Il démarre ensuite tout seul en arrière-plan. Puis télécharger le modèle (3,3 Go, une seule fois) :

```powershell
ollama pull gemma3:4b
```

`ministral-3:8b` (6 Go) n'est utile que pour refaire la comparaison des modèles : `ollama pull ministral-3:8b`.

### 4. Construire le corpus et la base

Toutes les commandes se lancent depuis la racine du projet, environnement virtuel activé.

```powershell
python -m neurolex.corpus.download        # télécharge les 25 documents dans data/raw/
python -m neurolex.corpus.check           # contrôle les fichiers téléchargés
python -m neurolex.preprocessing.parse    # extrait et nettoie le texte, dans data/clean/
python -m neurolex.embedding.chunk        # découpe en passages et vectorise, dans data/vectors/
python -m neurolex.retrieval.index        # remplit la base vectorielle
```

Le premier lancement de `chunk` télécharge le modèle d'embedding depuis Hugging Face (environ 500 Mo), puis tout tourne en local. L'ensemble prend quelques minutes.

### 5. Lancer l'application

```powershell
uvicorn neurolex.api.app:app
```

Puis ouvrir [http://127.0.0.1:8000](http://127.0.0.1:8000) dans le navigateur. L'API reste active tant que la fenêtre PowerShell est ouverte.

### Problèmes connus

- **Chemin contenant un accent (Windows).** Chroma ne sait pas relire sa base depuis un dossier dont le chemin contient un caractère accentué. Dans ce cas, la base est automatiquement placée dans `%LOCALAPPDATA%\neurolex\chroma`. La variable d'environnement `NEUROLEX_CHROMA_DIR` permet de choisir un autre emplacement.
- **Première réponse lente.** Ollama charge le modèle en mémoire à la première question, ce qui peut prendre une vingtaine de secondes.
- **Erreur 503 dans l'interface.** Ollama n'est pas lancé, ou le modèle n'est pas installé (`ollama list` pour vérifier).

## Utilisation

### Interface web

Sur [http://127.0.0.1:8000](http://127.0.0.1:8000) :

**Onglet "Conversation"**

Le champ du bas permet de poser une question. La réponse cite ses sources entre crochets, et un clic sur `[1]` mène à la source correspondante (document, page, extrait, lien vers le document en ligne).

Le panneau de gauche règle le nombre de passages donnés au LLM, filtre par filière ou par document, et choisit le modèle.

**Onglet "Analyse"**

Graphiques sur le corpus :
- Composition par format
- Volume des documents
- Passages par filière
- Taille des passages
- Mots-clés par document
- Mots les plus fréquents
- Carte des passages

Un clic sur un document revient à la conversation avec ce document comme filtre.

### API REST

La documentation interactive est sur [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

| Route | Rôle |
|---|---|
| `POST /chat` | réponse du LLM à une question, avec les sources citées. Exemple : `{"question": "Quelle est la puissance installée de l'usine marémotrice de la Rance ?"}` |
| `POST /search` | passages les plus proches d'une question, sans LLM |
| `GET /stats` | contenu de la base (nombre de passages, répartition par filière et par document) |
| `GET /models` | modèles installés dans Ollama |
| `GET /analytics` | indicateurs sur le corpus (onglet "Analyse") |
| `POST /index` | remplit la base (avec `{"rebuild": true}`, relance d'abord l'extraction et le découpage) |

### Scripts d'évaluation et d'analyse

```powershell
python -m neurolex.embedding.compare       # compare les tailles de passages et les modèles d'embedding (long)
python -m neurolex.retrieval.evaluate      # pose les questions de validation à la base
python -m neurolex.rag.evaluate            # compare les LLM sur les questions de validation (long)
python -m neurolex.analytics.indicators    # calcule les indicateurs de l'onglet Analyse
```

## Tests et évaluation

### Tests automatiques

```powershell
pip install -r requirements-dev.txt
python -m pytest
```

51 tests sur le nettoyage du texte, la conversion du wikitexte, la détection des formats, la validation de `sources.csv`, le découpage en passages, la lecture des citations et des refus du LLM, et le calcul des indicateurs. Ils n'ont besoin ni du réseau, ni des modèles, ni d'Ollama.

### Recette de bout en bout

Avec l'API lancée dans une autre fenêtre :

```powershell
python -m neurolex.recette
```

Ce script vérifie toute la chaîne en passant par l'API, comme le fait l'interface :
- Base remplie
- Modèle disponible
- Recherche
- Réponses aux 11 questions de validation de [`questions.md`](questions.md) (10 questions sur le corpus et une hors corpus)
- Indicateurs
- Interface.

Le détail est enregistré dans `data/rag/recette.json`.

### Limites connues

- Le LLM ne voit que les 5 passages les plus proches. Si le bon passage n'y est pas, il peut répondre avec un chiffre voisin au lieu de dire qu'il ne sait pas.
- Le projet de PPE 3 représente 37 % du corpus, et ses passages remontent souvent dans les résultats. Les filtres par filière ou par document permettent de le contourner.
- Chaque question est traitée seule, le système n'a pas de mémoire de la conversation.

Le bilan complet est dans le rapport, section "Évaluation et limites".

## Structure du dépôt

```
neurolex/
├── neurolex/                # code du projet
│   ├── common/              #   partagé : chemins, lecture de sources.csv et de questions.csv
│   ├── corpus/              #   étape 1 : téléchargement et contrôle du corpus
│   ├── preprocessing/       #   étape 2 : extraction et nettoyage du texte
│   ├── embedding/           #   étape 3 : découpage en passages, vectorisation, comparaison
│   ├── retrieval/           #   étape 4 : base vectorielle Chroma, indexation, évaluation
│   ├── rag/                 #   étape 5 : LLM local, pipeline RAG, évaluation des réponses
│   ├── analytics/           #   étape 7 : indicateurs sur le corpus
│   ├── api/                 #   étapes 4 à 7 : API REST FastAPI
│   ├── web/                 #   étapes 6 et 7 : interface web (HTML, CSS, JavaScript)
│   └── recette.py           #   étape 8 : recette de bout en bout
├── tests/                   # tests automatiques (pytest)
├── docs/                    # rapport, captures d'écran, scénario de démonstration
├── data/                    # données produites par le pipeline (non versionnées)
├── sources.csv              # liste des documents du corpus
├── corpus.lock.json         # empreinte de chaque document téléchargé
├── questions.csv            # questions de validation (lues par les scripts)
├── questions.md             # les mêmes questions, en version lisible
├── requirements.txt         # bibliothèques nécessaires à l'application
├── requirements-dev.txt     # bibliothèques supplémentaires pour les tests
└── pytest.ini               # configuration des tests
```

## Licences des documents

Les documents restent la propriété de leurs éditeurs. La licence de chacun est indiquée dans la colonne `license` de [`sources.csv`](sources.csv). Ils ne sont pas redistribués par ce dépôt, le script de téléchargement les récupère à leur adresse d'origine.
