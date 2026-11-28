# NeuroLex RAG : Rapport de projet

**Thématique :** Les énergies renouvelables en France

Ce rapport décrit, étape par étape, ce qui a été construit et pourquoi chaque choix a été fait.

## Sommaire

1. [Étape 1 : cadrage, corpus et stratégie d'ingestion](#étape-1--cadrage-corpus-et-stratégie-dingestion)
2. [Étape 2 : parsing et prétraitement](#étape-2--parsing-et-prétraitement)
3. [Étape 3 : chunking et vectorisation](#étape-3--chunking-et-vectorisation)
4. [Étape 4 : base vectorielle et API REST](#étape-4--base-vectorielle-et-api-rest)
5. [Étape 5 : recherche sémantique et RAG](#étape-5--recherche-sémantique-et-rag)
6. [Étape 6 : interface web](#étape-6--interface-web)
7. [Étape 7 : module de dataviz](#étape-7--module-de-dataviz)
8. [Étape 8 : finalisation](#étape-8--finalisation)
9. [Fonctionnement du système complet](#fonctionnement-du-système-complet)
10. [Évaluation et limites](#évaluation-et-limites)

## Étape 1 : Cadrage, corpus et stratégie d'ingestion

### 1.1 Objectif de l'étape

- Choisir une thématique
- Réunir un corpus de 20 à 50 documents dans des formats variés (PDF, HTML, DOCX, TXT)
- Écrire 10 questions de validation
- Organiser un dépôt Git propre

### 1.2 Thématique et périmètre

**Phrase de délimitation :**

> Les énergies renouvelables en France : état du parc et de la production (données 2024) et objectifs fixés par la troisième programmation pluriannuelle de l'énergie (PPE 3, horizon 2030-2035).

On exclut de ce corpus les énergies non renouvelables (nucléaire, fossiles), sauf quand un document les cite pour comparaison. On se limite aussi à la France, sans parler des autres pays. Enfin, on se concentrera plutôt sur la situation récente (données 2024, parfois 2023) et sur les objectifs de la PPE 3, le tout afin d'éviter d'avoir un sujet trop large.

### 1.3 Constitution du corpus

#### Critères de sélection

Chaque document a été retenu s'il remplissait les quatre conditions suivantes :

1. **Fiable** : un éditeur identifiable, de préférence public (ministère, SDES, Autorité environnementale) ou acteur de référence du secteur (RTE, Syndicat des énergies renouvelables). Wikipédia est utilisée pour les articles de synthèse sur des installations précises.
2. **Lien direct et stable** : l'URL pointe vers le document lui-même, pas vers une page qui contient le lien, permettant ainsi d'automatiser le téléchargement.
3. **Texte extractible** : pas de PDF scanné, bien sûr. Le texte doit pouvoir être lu par le modèle.
4. **Pertinent** : chaque document concerne au moins une filière renouvelable en France ou la politique qui l'encadre.

#### Composition

Le corpus contient 25 documents répartis dans les quatre formats demandés :

| Format | Nombre | Contenu |
|---|---|---|
| PDF | 9 | Panorama de l'électricité renouvelable 2024, Panorama de la chaleur renouvelable 2025 (SER), fiche parc de production RTE 2024, projet de PPE 3 et deux documents d'accompagnement, avis de l'Autorité environnementale, deux documents sur les idées reçues sur l'éolien (ministère, DREAL Auvergne-Rhône-Alpes) |
| HTML | 9 | 4 pages du SDES (résultats des Chiffres clés 2025, données définitives 2024, tableaux de bord éolien et solaire du 4e trimestre 2024), 2 pages du ministère (hydroélectricité, biogaz), 3 articles Wikipédia (éolien, solaire, hydroélectricité en France) |
| DOCX | 3 | Rapport de présentation et projet de décret sur les seuils de l'obligation d'achat, projet d'arrêté sur les études d'impact (éolien, méthanisation) |
| TXT | 4 | 4 articles Wikipédia en wikitexte brut (géothermie en France, usine de la Rance, parcs en mer de Saint-Nazaire et de Fécamp) |

Répartition par filière : 

| Filière | Nombre |
|---|---:|
| Éolien | 7 |
| Politique énergétique | 6 |
| Électricité renouvelable | 2 |
| Transverse | 2 |
| Hydraulique | 3 |
| Solaire | 2 |
| Chaleur renouvelable | 1 |
| Bioénergies | 1 |
| Géothermie | 1 |

On peut trouver plusieurs types de documents dans le corpus :
- Statistiques (SDES, RTE, Panorama)
- Textes de politique publique et réglementaires (PPE 3, décrets, arrêtés, avis de l'Ae)
- Vulgarisation (vrai/faux du ministère, fiche "idées reçues" de la DREAL)
- Articles encyclopédiques (Wikipédia)

#### Choix particuliers

**Pourquoi des DOCX de consultations publiques ?**
Les documents Word publiés directement sur Internet sont rares, car les institutions publient presque tout en PDF. J'aurais pu convertir moi-même certains PDF en DOCX, mais le site des consultations publiques du ministère fait exception. Les projets de textes y sont souvent publiés en `.docx`. Ces trois documents sont donc de vrais fichiers Word, et non des conversions faites par moi, ce qui est un plus.

**Pourquoi du wikitexte pour les TXT ?**
C'était le moyen le plus simple d'avoir des fichiers texte sans faire de conversion. Wikipédia fournit le texte source de chaque article en texte brut si on ajoute `action=raw` à l'URL. Cela nous permet d'avoir un fichier texte servi par l'éditeur, comme pour les autres formats. Il contient la syntaxe wiki, mais c'est un détail que je pourrai nettoyer à l'étape 2.

**Pourquoi le projet de PPE 3 et pas le texte final ?**
La PPE 3 a été adoptée par le décret n°2026-76 du 12 février 2026. Le document consolidé est publié sur Légifrance, mais je n'en ai pas trouvé de lien direct stable vers un fichier. Le corpus contient donc la version soumise à consultation en mars 2025, plus le document qui récapitule les changements apportés après la concertation.

#### Licences

La colonne `license` a été remplie en lisant les mentions légales de chaque site (lien en pied de page, rubrique "propriété intellectuelle" ou "réutilisation") :

| Valeur | Documents | D'où vient l'information |
|---|---|---|
| CC BY-SA 4.0 | 7 (Wikipédia) | pied de chaque page Wikipédia |
| Licence Ouverte (mentions légales SDES) | 4 (SDES) | mentions légales du SDES : publications sous licence ouverte, avec mention de la source et de la date |
| Information publique (CRPA art. L321-1) | 11 (ministère, DREAL, Autorité environnementale, consultations publiques) | règle générale : les informations publiques de l'administration sont librement réutilisables, sans altération et en citant la source |
| Réutilisation avec mention de la source | 1 (RTE) | mentions légales de rte-france.com |
| Droits réservés | 2 (Panoramas de l'électricité et de la chaleur, SER) | aucune licence de réutilisation publiée |

Pour ce projet, aucune de ces conditions ne pose problème. Les documents sont téléchargés depuis leur source pour un usage pédagogique. Ils ne sont pas redistribués, le dépôt ne les stocke pas directement, et l'application n'en affiche que de courts extraits, toujours avec leur source.

### 1.4 Téléchargement reproductible

#### Pourquoi ne pas versionner les documents ?

En dehors du problème assez évident du poids, c'est aussi plus simple pour éviter les problèmes de droits. Pointer vers la source officielle évite de les redistribuer. De plus, cela nous permet de garantir une meilleure traçabilité, car `sources.csv` se doit de donner le bon lien pour que le document associé puisse être extrait. C'est donc pratique pour savoir d'où vient chaque document, quand il a été consulté et sous quelle licence.

#### `sources.csv` : la référence du corpus

Une ligne par document, avec 8 colonnes :

| Colonne | Rôle |
|---|---|
| `filename` | nom du fichier dans `data/raw/`, et identifiant du document dans tout le pipeline |
| `format` | `pdf`, `html`, `docx` ou `txt` : décide quel lecteur utiliser à l'étape 2 |
| `sector` | filière : éolien, solaire, hydraulique... : servira à filtrer les recherches et à la dataviz (étape 7) |
| `title`, `publisher` | titre et éditeur, pour l'affichage des sources sous chaque réponse (étape 6) |
| `url` | adresse de téléchargement |
| `access_date` | date de vérification du lien |
| `license` | conditions de réutilisation |

#### Le script `neurolex/corpus/download.py`

Commande : `python -m neurolex.corpus.download`. Il lit et valide `sources.csv`, télécharge les documents manquants, vérifie le contenu et met à jour `corpus.lock.json` avec l'empreinte SHA-256, la taille et la date de chaque document.

Choix techniques et justifications :

**Bibliothèques utilisées** :
  - `urllib` : effectuer les requêtes HTTP(S) et récupérer le contenu des documents
  - `csv` : lire et valider les lignes de `sources.csv`
  - `hashlib` : calculer l'empreinte SHA-256 de chaque document téléchargé
  - `concurrent.futures` : lancer plusieurs téléchargements en parallèle
  - `truststore` : utiliser le magasin de certificats du système pour vérifier les connexions HTTPS

**Pourquoi détecter le format par le contenu et non par l'extension ou l'en-tête HTTP ?**
Un lien mort ou une bannière de cookies renvoie souvent une page HTML avec un code 200. Sans ce contrôle, un fichier `.pdf` pourrait en réalité contenir une page d'erreur, et le problème n'apparaîtrait qu'à l'étape 2.

**Nouvelles tentatives pour les erreurs passagères ?**
Certaines erreurs que l'on peut recevoir (HTTP 429, 500, 502, 503, 504, coupures réseau) sont passagères et peuvent généralement être contournées en réessayant simplement le téléchargement.

**Pourquoi 4 téléchargements en parallèle ?**
Parce que c'est nettement plus rapide qu'en séquentiel, sans surcharger les serveurs. Le script s'identifie avec un `User-Agent` explicite, comme Wikipédia le demande.

#### Utilité du `corpus.lock.json`

Les documents en ligne évoluent souvent. Le but de ce fichier de verrouillage versionné est de garder l'empreinte SHA-256 de chaque document au moment du téléchargement. Ainsi, au téléchargement suivant ou au contrôle, une empreinte différente est signalée, et on sait que les réponses du RAG peuvent changer et pourquoi. C'est le même principe que `package-lock.json` en JavaScript, pour ceux qui connaissent.

### 1.5 Contrôle du corpus : `neurolex/corpus/check.py`

Commande : `python -m neurolex.corpus.check`. Le script vérifie :

| Contrôle | Gravité |
|---|---|
| `sources.csv` bien formé (colonnes, formats, extensions, URL, doublons) | erreur |
| 20 à 50 documents | erreur |
| les quatre formats sont présents | avertissement |
| chaque fichier existe et n'est pas vide | erreur |
| le contenu correspond au format déclaré | erreur |
| au moins 200 mots extractibles (5 premières pages pour un PDF) | avertissement |
| empreinte identique à celle de `corpus.lock.json` | avertissement |
| aucun fichier de `data/raw/` absent de `sources.csv` | avertissement |

Le seuil de 200 mots permet de repérer les PDF scannés et les pages web générées en JavaScript dont le HTML téléchargé est presque vide. L'extraction de texte utilisée ici est volontairement simple (`pypdf` pour les PDF, la bibliothèque standard pour le reste). Elle sert seulement au contrôle. Le vrai parsing, plus soigné, est l'objet de l'étape 2.

### 1.6 Questions de validation

Les 10 questions sont dans `questions.csv`, une par ligne, avec la réponse attendue, l'extrait exact à retrouver dans le texte ("15,8 %") et le ou les documents sources. C'est ce fichier que lisent les scripts. `questions.md` présente les mêmes questions de façon lisible, avec les remarques et les cases de vérification. Elles ont été écrites selon ces règles :
- Une seule réponse factuelle et vérifiable.
- Une formulation différente du texte source, pour tester la recherche par le sens et pas par mots-clés exacts
- Une répartition sur les quatre formats (HTML 4, PDF 3, DOCX 1, TXT 2) et sur plusieurs filières

Il y a également une question de contrôle hors corpus (Q0) pour vérifier à l'étape 5 que le modèle répond "je ne sais pas" au lieu d'inventer.

### 1.7 Organisation du dépôt

```
neurolex-rag/
├── neurolex/                # package Python contenant le code du projet
│   ├── common/              #   partagé par toutes les étapes
│   │   ├── paths.py         #     chemins de tous les fichiers et dossiers du projet
│   │   ├── sources.py       #     lecture et validation de sources.csv
│   │   ├── questions.py     #     lecture de questions.csv
│   │   └── text.py          #     comptage des mots
│   ├── corpus/              #   étape 1
│   │   ├── files.py         #     format réel d'un fichier, empreintes, corpus.lock.json
│   │   ├── download.py      #     téléchargement
│   │   └── check.py         #     contrôle
│   ├── preprocessing/       #   étape 2
│   │   └── parse.py         #     extraction et nettoyage du texte
│   ├── embedding/           #   étape 3
│   │   ├── chunk.py         #     découpage et vectorisation
│   │   └── compare.py       #     comparaison des tailles et des modèles
│   ├── retrieval/           #   étape 4
│   │   ├── store.py         #     base vectorielle Chroma : indexation, recherche, statistiques
│   │   ├── index.py         #     indexation en ligne de commande
│   │   └── evaluate.py      #     les questions de validation posées à la base
│   ├── rag/                 #   étape 5
│   │   ├── llm.py           #     appel du LLM local (Ollama)
│   │   ├── pipeline.py      #     recherche, prompt, réponse et sources
│   │   └── evaluate.py      #     évaluation des réponses
│   ├── analytics/           #   étape 7
│   │   └── indicators.py    #     indicateurs sur le corpus
│   ├── api/                 #   étapes 4 à 7
│   │   └── app.py           #     API REST FastAPI
│   ├── web/                 #   étapes 6 et 7 : interface web, servie par l'API
│   │   ├── index.html       #     structure de la page
│   │   ├── style.css        #     apparence
│   │   ├── app.js           #     conversation : appels à l'API et affichage
│   │   ├── charts.js        #     fonctions de dessin des graphiques (SVG)
│   │   └── analysis.js      #     onglet Analyse
│   └── recette.py           #   étape 8 : recette de bout en bout
├── tests/                   # étape 8 : tests automatiques (pytest)
├── docs/rapport.md          # rapport de projet (ce document)
├── docs/demo.md             # scénario de démonstration
├── data/raw/                # documents bruts (étape 1)
├── data/clean/              # textes nettoyés, un JSON par document (étape 2)
├── data/vectors/            # passages et vecteurs (étape 3)
├── data/chroma/             # base vectorielle (étape 4)
├── data/rag/                # réponses de l'évaluation du RAG (étape 5)
├── data/analytics/          # indicateurs sur le corpus (étape 7)
├── sources.csv              # référence du corpus
├── corpus.lock.json         # empreintes
├── questions.csv            # questions de validation (lues par les scripts)
├── questions.md             # les mêmes questions, en version lisible
├── requirements.txt         # bibliothèques nécessaires à l'exécution du code
├── requirements-dev.txt     # bibliothèques supplémentaires pour les tests (étape 8)
├── pytest.ini               # configuration des tests (étape 8)
└── .gitignore               # ignore les pycache et surtout les données (tout le dossier data/)
```

Le code est rangé en sous-dossiers, un par étape du pipeline, plus un dossier `common/` pour ce qui sert à plusieurs étapes. Les commandes suivent la même organisation : `python -m neurolex.<dossier>.<module>`, par exemple `python -m neurolex.corpus.download`. Tous les chemins (`data/raw/`, `data/clean/`...) sont définis à un seul endroit, `common/paths.py` : déplacer un dossier ne demande de modifier qu'une ligne.

Cette organisation date de l'étape 4. Jusque-là, les six modules étaient rangés à plat dans `neurolex/`, ce qui devenait difficile à lire à mesure que les étapes s'ajoutaient.

## Étape 2 : parsing et prétraitement

### 2.1 Objectif de l'étape

Transformer les 25 documents bruts de `data/raw/` dans 4 formats différents en textes propres et homogènes, prêts à être découpés et vectorisés à l'étape 3.

Commande : `python -m neurolex.preprocessing.parse`. Pour chaque document, le script suit 4 étapes :

1. **Lecture** : on a un lecteur par format (`read_pdf`, `read_html`, `read_docx`, `read_txt`) qui nous sert à extraire le texte du document.
2. **Filtrage** : on retire tout ce qui n'est pas du contenu (en-têtes de page, menus, références...).
3. **Normalisation** : on utilise une fonction `clean()`, commune à tous les formats, qui normalise la sortie pour produire un résultat lisible par le modèle.
4. **Export** : on écrit un fichier JSON par document dans `data/clean/`.

Les fichiers de `data/raw/` ne sont jamais modifiés.

### 2.2 Les PDF

Le sujet propose pdfplumber ou PyPDF comme bibliothèques pour extraire le texte des fichiers PDF. Je les ai comparés sur la page 6 du Panorama de l'électricité renouvelable, qui est mise en page sur deux colonnes.

**pdfplumber** lit la page ligne par ligne, d'un bord à l'autre, et mélange donc les deux colonnes. Cela donne quelque chose comme :
> "Évolutions de la programmation à mettre en place pour accueillir la production renouvelable, pluriannuelle de l'énergie ainsi que la quote-part associée, qui est payée par l'ensemble"

**pypdf** suit l'ordre dans lequel le texte a été écrit dans le fichier, qui respecte ici les colonnes :
> "Évolutions de la programmation pluriannuelle de l'énergie Le Gouvernement a ouvert la concertation préalable au public sur la 3e Stratégie nationale bas-carbone [...]"

Pour des raisons évidentes, j'ai choisi pypdf. Il laisse quelques défauts d'espacement ("d ’action", "macro -économiques"), mais ils se corrigent facilement avec des expressions régulières.

Pour ce qui est du filtrage propre aux PDF, on commence par retirer les en-têtes et les pieds de page. Ensuite, on retire les numéros de page, et enfin les lignes de sommaire.

Le texte est gardé page par page dans le JSON (champ `pages`). Cela permettra de citer la page exacte d'un PDF dans les réponses.

### 2.3 Les HTML

Le sujet propose BeautifulSoup ou trafilatura. Trafilatura devine automatiquement le contenu principal d'une page, ce qui est pratique sur des sites inconnus, mais notre corpus ne vient que de 3 sites, dont on connaît la structure. BeautifulSoup, lui, peut conserver les tableaux, qui contiennent beaucoup de chiffres (production hydraulique par année sur Wikipédia, par exemple). J'ai donc choisi BeautifulSoup.

Pour chaque site, on part du conteneur du contenu principal :

| Site | Conteneur | Bruit retiré à l'intérieur |
|---|---|---|
| Wikipédia | `.mw-parser-output` | appels de note `[12]`, liens "modifier", bandeaux, palettes de navigation, sections "Notes et références", "Voir aussi"... |
| ecologie.gouv.fr | `div.node--view-mode-full` | fil d'Ariane, boutons de partage, fenêtre "Paramètres d'affichage" |
| SDES | `article.full` | sections "Publications associées", "Mots clés", "Partager cet article" |

L'arbre HTML est ensuite converti en blocs Markdown (titres `<h2>` marqués `## `, paragraphes `<p>`, éléments de liste `<li>` marqués `- `, tableaux transformés en cellules séparées par ` | `, etc.).

### 2.4 Les DOCX

Les paragraphes et les tableaux sont lus dans l'ordre du document. Comme pour HTML, le style Word de chaque paragraphe est transformé en blocs Markdown ("Heading" devient un titre `## `, "List Paragraph" devient un élément de liste `- `, etc.).

Les lignes sans aucune lettre ni chiffre ("--", "***", utilisées comme séparateurs) sont retirées par `clean()`.

*Bug rencontré pendant le développement : Dans un tableau, une cellule fusionnée sur plusieurs colonnes est renvoyée par python-docx une fois par colonne. On ne la garde qu'une fois, sinon son texte serait répété. Ce défaut n'a été repéré qu'à l'étape 7.*

### 2.5 Les TXT

Les 4 fichiers TXT sont du wikitexte brut, il fallait donc retirer la syntaxe wiki sans perdre le contenu, ce qui s'est révélé bien plus difficile que je ne l'imaginais. Wikipédia écrit beaucoup de chiffres à l'intérieur de "modèles" `{{...}}` :

| Modèle | Occurrences | Exemple | Résultat |
|---|---:|---|---|
| `Unité` | 114 | `{{Unité\|60\|km\|2}}` | 60 km² |
| `date` | 56 | `{{date\|15 mai 2024}}` | 15 mai 2024 |
| `nobr` | 33 | `{{nobr\|480 mégawatts}}` | 480 mégawatts |
| `nombre` | 20 | `{{nombre\|240\|[[watt\|MW]]}}` | 240 MW |

Un nettoyage naïf qui supprime tous les modèles effacerait des centaines de chiffres. C'est pourquoi je n'ai pas utilisé la bibliothèque `mwparserfromhell`. Sa fonction de nettoyage (`strip_code`) supprime les modèles, ce qui aurait posé des problèmes.

Il a donc fallu écrire un lecteur capable de convertir les modèles porteurs de contenu et de supprimer les autres (infobox, références, liens vers des sources, bandeaux, etc.). Les modèles et les liens peuvent s'imbriquer, comme dans `{{nombre|240|[[watt|MW]]}}`. Le script traite donc toujours l'élément le plus intérieur d'abord, et recommence jusqu'à ce qu'il n'en reste plus.

Le reste est plus simple :
- les liens `[[cible|texte]]` deviennent "texte" ;
- les images, les catégories, les références `<ref>`, les galeries et le gras ou l'italique sont retirés ;
- les titres `== Titre ==` deviennent `## Titre` ;
- les sections de fin d'article sont retirées, comme en HTML.

### 2.6 Normalisation commune : `clean()`

Toutes les sorties passent par la même fonction, qui applique ces règles dans l'ordre :

| Règle | Avant | Après |
|---|---|---|
| Normalisation Unicode | `Ã©nergie` | `énergie` |
| Espaces | `15,8 %` | `15,8 %` |
| Ligatures | `ﬁlière` | `filière` |
| Apostrophes | `l’éolien` | `l'éolien` |
| Puces | `` | `- ` |
| Mot coupé en fin de ligne, suite en minuscule | `re-⏎présentative` | `représentative` |
| Mot composé coupé, suite en majuscule (on garde le tiret) | `Hauts-de-⏎France` | `Hauts-de-France` |
| Espaces parasites des PDF | `d ’action`, `7 ,2 %`, `macro -économiques` | `d'action`, `7,2 %`, `macro-économiques` |
| Espaces multiples | `20   GW` | `20 GW` |
| Lignes sans lettre ni chiffre | `***`, `--` | (supprimées) |
| Retours à la ligne au milieu d'une phrase | `L'éolien terrestre devrait⏎suivre la même tendance.` | `L'éolien terrestre devrait suivre la même tendance.` |

Pour la dernière règle, une ligne est rattachée à la précédente sauf si la précédente se termine par une ponctuation de fin de phrase ou si la ligne est un titre, un élément de liste ou une rangée de tableau.

On conserve les sauts de paragraphe et les titres, pour que l'étape 3 puisse découper le texte en respectant les paragraphes et les sections au lieu de couper au milieu d'une phrase.

*Bug rencontré pendant le développement : les puces Wingdings sont des caractères Unicode "privés", invisibles dans un éditeur. En copiant le code, ils ont été perdus et la table de remplacement contenait une chaîne vide. Or `texte.replace("", "-")` insère un tiret entre **chaque** caractère ("-L-u-s-i-n-e-"). Ces caractères sont désormais écrits avec leur code (`"\uf0a7"`) plutôt que tels quels. Le piège s'est d'ailleurs reproduit plus tard : l'outil d'édition utilisé pendant le projet reconvertissait automatiquement ces codes en caractères invisibles. Le code a été vérifié et corrigé lors de la réorganisation de l'étape 4.*

### 2.7 Format de sortie

Un fichier JSON par document, qui garde le même nom que le fichier d'origine. J'ai choisi JSON parce qu'il permet de stocker facilement des métadonnées et qu'il est simple à lire avec Python, ce qui devrait m'éviter des migraines aux étapes suivantes.

```json
{
  "source": "ppe3_projet_consultation_2025.pdf",
  "format": "pdf",
  "title": "Projet de PPE n°3 soumis à la consultation (mars 2025)",
  "publisher": "Ministère chargé de l'énergie",
  "sector": "politique",
  "url": "https://...",
  "license": "Information publique (CRPA art. L321-1)",
  "access_date": "2026-11-21",
  "processed_date": "2026-11-21",
  "char_count": 573640,
  "word_count": 90825,
  "text": "...",
  "pages": [{"page": 1, "text": "..."}, ...]
}
```

Les métadonnées viennent de `sources.csv`. Le champ `pages` n'existe que pour les PDF. Les pages vides après nettoyage, comme les pages de couverture faites uniquement d'images, n'y figurent pas.

### 2.8 Contrôle qualité

À la fin du traitement, le script affiche le nombre de mots de chaque document et signale ceux qui en ont moins de 200.

Mais surtout, il vérifie que la réponse de chaque question de validation est toujours présente dans le texte nettoyé de son document (colonnes `excerpt` et `sources` de `questions.csv`, fonction `check_answers()`). Si une règle de nettoyage casse "240 MW" ou "15,8 %", par exemple, on le détecte tout de suite, au lieu de s'en rendre compte à l'étape 8.

Résultat : 25 documents traités, 0 erreur, et les 10 réponses sont présentes dans le texte nettoyé de leur document.

Volume après nettoyage (extrait) :

| Document | Format | Mots |
|---|---|---:|
| Projet de PPE 3 | PDF (217 pages) | 90 825 |
| Panorama de la chaleur renouvelable | PDF (71 pages) | 26 641 |
| Énergie éolienne en France | HTML | 25 647 |
| Panorama de l'électricité renouvelable | PDF (50 pages) | 12 665 |
| Géothermie en France | TXT | 6 038 |
| Biogaz (ministère) | HTML | 4 578 |
| Données définitives 2024 (SDES) | HTML | 3 482 |
| Fiche parc RTE | PDF (2 pages) | 699 |
| Tableau de bord éolien T4 2024 (SDES) | HTML | 624 |
| Rapport de présentation (seuils OA) | DOCX | 571 |

Le corpus nettoyé compte au total environ 245 000 mots, dont plus d'un tiers pour le seul projet de PPE 3.

### 2.9 Limites

On note quand même quelques limites sur notre façon d'extraire les informations des documents.

- **Infographies** : on perd totalement les infographies. Les seules choses que l'on arrive à extraire sont les chiffres, mais sans leur mise en page ils sont difficiles à rattacher à leur libellé.
- **Défauts de pypdf non corrigés** : j'ai dit plus tôt que les quelques espaces au milieu des mots seraient simples à corriger, mais il faut faire attention à ne pas casser des nombres légitimes comme "2 577".
- **Notes de bas de page des PDF** : leur numéro reste parfois collé au mot ("dossier13"). Ce n'est pas très grave, mais il me semble important de le noter.
- **Tableaux wiki** (`{| ... |}`) : on les retire totalement des fichiers TXT. Mais comme un seul tableau était concerné dans le corpus, je me suis dit que cela ne valait pas la peine de corriger ce défaut.

## Étape 3 : chunking et vectorisation

### 3.1 Objectif de l'étape

Découper les 25 textes nettoyés en passages de taille contrôlée, puis transformer chaque passage en vecteur avec un modèle d'embedding exécuté en local. Ce sont ces vecteurs qui vont nous permettre de faire de la recherche sémantique. L'idée est de vectoriser les questions de la même façon, et ensuite de chercher les passages dont le vecteur est le plus proche.

Deux nouvelles commandes :
- `python -m neurolex.embedding.compare` compare plusieurs tailles de passages et plusieurs modèles sur les 10 questions de validation
- `python -m neurolex.embedding.chunk` produit le découpage et les vecteurs définitifs avec la configuration retenue

### 3.2 Découpage des passages

Le découpage est écrit à la main dans `chunk.py`, sans utiliser LangChain ni LlamaIndex comme le préconisait l'énoncé. Le principe est le même que leurs découpeurs récursifs (paragraphes, puis phrases), mais j'ai préféré en faire un moi-même pour plusieurs raisons.

D'abord parce qu'en écrire un moi-même me permet d'apprendre et de comprendre comment ces découpeurs fonctionnent. Mais aussi parce que le découpeur utilisé ici avait besoin de deux choses que ceux de LangChain ou LlamaIndex ne proposaient pas, à savoir garder la page de chaque passage PDF et le titre de section de chaque passage.

Voici les règles que j'ai implémentées dans ce découpeur :
1. **On ne coupe jamais au milieu d'une phrase.** Le texte est découpé en paragraphes, puis en phrases. On détecte la fin d'une phrase en cherchant une ponctuation forte suivie d'une majuscule, d'un chiffre ou d'un guillemet. Cela évite de couper dans "art. L. 321-1" ou "15,8 %" par exemple. Les phrases sont ensuite regroupées jusqu'à la taille visée.
2. **Chevauchement.** Chaque passage commence par la fin du précédent. On a préféré cette solution à un chevauchement par phrases entières, car ce dernier donnait des chevauchements presque toujours vides. La plupart des phrases du corpus dépassent 100 caractères, et ne rentraient donc jamais dans la limite. Avec la reprise de la fin de phrase, presque toutes les paires se chevauchent, et une information à cheval sur deux passages reste ainsi lisible en entier dans au moins l'un des deux.
3. **Un passage ne mélange jamais deux sections.** Un titre `## ` ferme le passage en cours, et chaque passage retient le titre de sa section.
4. **Les PDF sont découpés en continu.** À l'étape 2, nous avions découpé les PDF page par page. J'ai préféré revenir sur cette décision, car le découpage page par page coupait les phrases à cheval sur deux pages. On obtenait des passages comme "hydroélectriques." ou "réindustrialisation de la France.", sans aucun sens seuls. 
On va donc préférer un découpage continu. Chaque phrase garde le numéro de sa page, et un passage retient la page de sa première phrase. On fait aussi attention à recoller les phrases coupées par un saut de page. Si une page se termine sans ponctuation finale et que la suivante commence par une minuscule, les deux morceaux sont réunis.
5. **Les passages de moins de 4 mots sont retirés.** Ce sont généralement des restes de mise en page ("4.1.", "Figure 10.", "Sommaire") qui n'ont pas été supprimés par l'étape de nettoyage.

### 3.3 Ajouter le contexte au passage vectorisé

Prenons le passage qui contient la réponse à la Q10 : "La puissance unitaire des éoliennes est de 6 mégawatts installés, pour une puissance totale du parc de 480 mégawatts installés [...]". Il ne dit pas de quel parc il parle, cette information est dans le titre du document. Le texte donné au modèle est donc le titre du document et la section, suivis du passage :

```
Parc éolien en mer de Saint-Nazaire (wikitexte) – Descriptif
Ce parc éolien en mer de 78 km² est construit entre douze et vingt kilomètres des côtes [...]
La puissance unitaire des éoliennes est de 6 mégawatts installés, pour une puissance totale
du parc de 480 mégawatts installés [...]
```

Le texte stocké et affiché à l'utilisateur reste le passage seul. Seul le vecteur bénéficie de ce contexte.

### 3.4 Choix des modèles comparés

Notre corpus étant en français, le modèle `all-MiniLM-L6-v2` proposé par le sujet (entraîné uniquement sur l'anglais) est d'emblée écarté. Voici les alternatives multilingues envisagées :

| Modèle | Paramètres | Dimensions | Longueur max. | Remarque |
| --- | --- | --- | --- | --- |
| `all-MiniLM-L6-v2` | 23 M | 384 | 256 tokens | Anglais uniquement (écarté) |
| `paraphrase-multilingual-MiniLM-L12-v2` | 118 M | 384 | 128 tokens | Multilingue, rapide, mais fenêtre courte |
| `multilingual-e5-small` | 118 M | 384 | 512 tokens | Multilingue, préfixes `query:` et `passage:` requis |
| `bge-m3` | 568 M | 1024 | 8192 tokens | Très précis, mais 5 fois plus lourd et lent |

* **Paramètres :** nombre de poids appris (118 M de paramètres occupent environ 470 Mo). Plus il y en a, plus le modèle est fin mais lent.
* **Dimensions :** taille du vecteur résumant le sens du texte (384 nombres). Plus il est grand, plus la représentation est précise, mais plus la recherche est lourde.
* **Longueur maximale :** capacité de lecture en *tokens*. Les tokens sont le résultat du découpage des mots, des "unités de sous-mots" en somme. Un token représente environ 3 à 4 caractères en français.

On retient les deux modèles multilingues. Ils ont la même taille et les mêmes dimensions, si bien que la comparaison porte uniquement sur leur qualité. On garde `bge-m3` comme option de secours, car sa lenteur sur ordinateur portable le rend impraticable pour tester 4 découpages du corpus.

**Points d'attention :**

* **Troncature :** au-delà de sa limite, un modèle ignore silencieusement la fin du texte. Avec 128 tokens (~500 caractères), MiniLM coupe les passages longs, le script mesure donc le taux de troncature.
* **Préfixes e5 :** `multilingual-e5-small` exige `query: ` devant les questions et `passage: ` devant les documents pour rester performant. On les ajoute automatiquement dans la fonction `embed()`.
* **Normalisation :** les vecteurs sont ramenés à une norme de 1, réduisant la similarité à un simple produit scalaire et accélérant les étapes 4 et 5.

### 3.5 Protocole de comparaison

`compare.py` teste chaque combinaison de modèle et de taille : 2 modèles testés sur 4 tailles (300, 500, 800 et 1 200 caractères). Pour chaque configuration :

1. Le corpus est découpé et vectorisé
2. Les 10 questions de `questions.csv` sont vectorisées
3. Pour chaque question, les passages sont classés par similarité, et on note le rang du premier passage pertinent. *(Un passage est pertinent s'il vient du bon document et contient la réponse attendue.)*

On en ressort trois mesures :

- **Hit@1** : part des questions dont le premier résultat est pertinent.
- **Hit@5** : part des questions ayant au moins un passage pertinent dans le top 5. C'est la mesure la plus importante pour nous, car le RAG de l'étape 5 donnera plusieurs passages au LLM, pas un seul.
- **MRR** (mean reciprocal rank) : mesure la position du premier passage pertinent en faisant la moyenne de $1/\text{rang}$ sur toutes les questions (1 s'il est toujours 1er, 0,5 s'il est 2e, 0,33 s'il est 3e, 0 s'il est absent). Le MRR permet de départager deux modèles en récompensant celui qui remonte la bonne réponse le plus haut dans le classement.

Pour que le test soit juste, j'ai d'abord vérifié que chaque réponse figure bien dans au moins un passage, pour toutes les tailles. Une question ratée vient ainsi du modèle et non du découpage.

### 3.6 Résultats

| Modèle | Taille | Passages | Tronqués | Durée | Hit@1 | Hit@5 | MRR |
|---|---:|---:|---:|---:|---:|---:|---:|
| MiniLM-L12 multilingue | 300 | 7 205 | 3 % | 154 s | 1/10 | 2/10 | 0,17 |
| MiniLM-L12 multilingue | 500 | 4 636 | 44 % | 122 s | 2/10 | 4/10 | 0,29 |
| MiniLM-L12 multilingue | 800 | 2 757 | 93 % | 70 s | 2/10 | 3/10 | 0,28 |
| MiniLM-L12 multilingue | 1 200 | 1 745 | 95 % | 47 s | 2/10 | 7/10 | 0,34 |
| multilingual-e5-small | 300 | 7 205 | 0 % | 189 s | 3/10 | 7/10 | 0,48 |
| multilingual-e5-small | 500 | 4 636 | 0 % | 191 s | 4/10 | 6/10 | 0,53 |
| multilingual-e5-small | 800 | 2 757 | 0 % | 174 s | 4/10 | 7/10 | 0,55 |
| multilingual-e5-small | 1 200 | 1 745 | 1 % | 169 s | 4/10 | 7/10 | 0,54 |

La durée est celle de la vectorisation du corpus, sur un ordinateur portable sans utiliser la carte graphique. Rang du premier passage pertinent pour chaque question ("-" : au-delà du 10e) :

| Configuration | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 | Q8 | Q9 | Q10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| MiniLM / 300 | 1 | - | 2 | - | - | - | - | - | 10 | 8 |
| MiniLM / 500 | 1 | 3 | 2 | 9 | - | - | - | - | - | 1 |
| MiniLM / 800 | 7 | 3 | 1 | - | - | 8 | - | - | 6 | 1 |
| MiniLM / 1 200 | 5 | 3 | 1 | 9 | - | 3 | - | 4 | 5 | 1 |
| e5-small / 300 | 2 | 1 | 1 | - | 3 | - | 1 | - | 2 | 2 |
| e5-small / 500 | 2 | 1 | 2 | 9 | 7 | - | 1 | - | 1 | 1 |
| e5-small / 800 | 1 | 1 | 3 | 9 | - | 2 | 1 | 10 | 1 | 2 |
| e5-small / 1 200 | 4 | 1 | 1 | - | - | 8 | 1 | 2 | 1 | 2 |

**Analyse**

- **e5-small est meilleur que le MiniLM multilingue pour toutes les tailles** : son MRR va de 0,48 à 0,55, contre 0,17 à 0,34. Cette différence s'explique par leur entraînement. e5 a été entraîné spécifiquement pour la recherche sémantique (associer une question à un passage qui y répond), alors que le MiniLM l'a été pour reconnaître des phrases de même sens.
- **La troncature du MiniLM se vérifie.** 44 % des passages dépassent sa limite dès 500 caractères, et plus de 90 % à 800 et 1 200. Sa rapidité apparente vient de là : il calcule moins puisqu'il lit moins.
- **Pour e5, la taille compte peu**. 6 à 7 questions sur 10 sont trouvées dans les 5 premiers passages, quelle que soit la taille. Avec 10 questions, un écart d'une question (10 points) n'est pas significatif.

Les échecs sont surtout liés aux documents eux-mêmes :
- Q4 tire sa réponse de l'infographie de RTE, or les chiffres sont extraits sans leur libellé.
- Q5 est trouvée avec des passages courts mais pas longs, car le chiffre y est noyé dans un texte plus long.
- Q6 souffre de la domination du projet de PPE 3. Des dizaines de passages parlent d'objectifs de consommation et se disputent la première place.

**Configuration retenue**

On va retenir `multilingual-e5-small`, avec des passages de 800 caractères et un chevauchement de 150. C'est elle qui obtient le meilleur MRR (0,55), le meilleur Hit@1 (à égalité) et un Hit@5 de 7/10, sans troncature. À qualité égale, elle produit 40 % de passages en moins que la taille 500 (2 757 contre 4 636), ce qui rend la recherche plus rapide. Enfin, la taille reste adaptée à l'étape 5. 5 passages de 800 caractères représentent environ 4 000 caractères de contexte, ce qui reste raisonnable pour un petit LLM local.

### 3.7 Volume et répartition

Avec la configuration retenue (passages de 800 caractères, chevauchement de 150), le corpus donne 2 757 passages, d'une longueur médiane de 690 caractères (de 49 à 949). Aucun ne dépasse la longueur maximale du modèle (512 tokens).

La répartition est très déséquilibrée :
| Document | Passages | Part |
|---|---:|---:|
| Projet de PPE 3 | 1 052 | 38 % |
| Panorama de la chaleur renouvelable | 299 | 11 % |
| Énergie éolienne en France (Wikipédia) | 267 | 10 % |
| Avis de l'Autorité environnementale sur la PPE 3 | 227 | 8 % |
| Énergie solaire en France (Wikipédia) | 213 | 8 % |

Les documents liés à la PPE 3 (le projet et l'avis de l'Ae) fournissent à eux seuls 46 % des passages. Cela pose problème, parce que sur une question vague, ces passages ont statistiquement plus de chances d'occuper les premières places. On en tiendra compte à l'étape 5, par exemple en limitant le nombre de passages retenus par document ou en filtrant par filière.

### 3.8 Fichiers produits

Dans `data/vectors/`, non versionné :

| Fichier | Contenu |
|---|---|
| `chunks.json` | la liste des passages avec identifiant (`<document>-<numéro>`), texte, page, section, et métadonnées du document (titre, éditeur, filière, format, URL) |
| `vectors.npy` | une matrice numpy (nombre de passages × dimension). La ligne *i* est le vecteur du passage *i* de `chunks.json` |
| `config.json` | le modèle, la taille, le chevauchement et la date : l'étape 4 doit vectoriser les questions avec le même modèle |
| `comparison.json` | les résultats détaillés de `compare.py` |

## Étape 4 : base vectorielle et API REST

### 4.1 Objectif de l'étape

Donner au projet une mémoire durable. On va ranger les passages et leurs vecteurs dans une base vectorielle locale et persistante, puis exposer l'indexation et la recherche à travers une API REST.

Trois commandes ont été ajoutées cette fois :
- `python -m neurolex.retrieval.index` range dans la base les passages et les vecteurs produits à l'étape 3
- `python -m neurolex.retrieval.evaluate` pose les questions de validation à la base
- `uvicorn neurolex.api.app:app --reload` lance l'API. La page `http://127.0.0.1:8000/docs`, générée par FastAPI, documente chaque route et permet de la tester depuis le navigateur.

C'est également à cette étape qu'une réorganisation du projet a été faite, avec des sous-packages pour chaque étape.

### 4.2 Choix de la base : Chroma

Le sujet propose quatre bases. Comparées pour notre cas :

| Base | Fonctionnement | Pour notre projet |
|---|---|---|
| Chroma | bibliothèque embarquée, base enregistrée dans un dossier | un simple `pip install`, stocke ensemble vecteurs, textes et métadonnées, et surtout sait filtrer sur les métadonnées |
| FAISS | bibliothèque de recherche de vecteurs, très rapide | ne stocke que les vecteurs, les textes et métadonnées seraient à gérer à part, ce qui reviendrait à écrire une seconde base à la main |
| Qdrant | serveur dédié, à lancer avec Docker | très complet, mais un service de plus à installer et à démarrer, pour 2 757 passages seulement |
| pgvector | extension de PostgreSQL | demande d'installer et d'administrer un serveur PostgreSQL |

J'ai choisi **Chroma**. Notre volume est petit et le projet doit tourner sur un ordinateur portable sans service à démarrer. De plus, le filtrage sur les métadonnées est utile pour la suite. Près de la moitié des passages viennent de la filière "politique" (dont la PPE 3), et pouvoir restreindre une recherche à une filière ou à un document est le moyen le plus simple de limiter cette domination.

La base est enregistrée dans `data/chroma/`. Comme le reste de `data/`, elle n'est pas versionnée : elle se reconstruit en une commande. Pour retrouver rapidement les vecteurs proches, Chroma utilise un index HNSW, un graphe qui relie chaque vecteur à ses voisins. La recherche est approximative (elle manque parfois un voisin), mais sur moins de 3 000 passages, l'effet est négligeable.

### 4.3 Contenu de la base

Les passages sont rangés dans une collection (l'équivalent d'une table), que l'on nomme assez sobrement `neurolex`. Pour chaque passage :

| Champ | Exemple | Rôle |
|---|---|---|
| `id` | `wikipedia_usine_maremotrice_rance.txt-3` | clé primaire (document + numéro du passage) |
| `embedding` | 384 nombres | vecteur calculé à l'étape 3 |
| `document` | "L'usine marémotrice de la Rance..." | texte du passage, renvoyé à l'utilisateur |
| `metadata` | `source`, `title`, `publisher`, `sector`, `format`, `url`, `page`, `section` | métadonnées permettant de citer la source et de filtrer la recherche |

La collection garde elle-même la trace de sa configuration (le modèle d'embedding, la dimension des vecteurs, la taille des passages, le chevauchement et la date d'indexation).

### 4.4 Indexation

L'indexation lit les trois fichiers de `data/vectors/` (`chunks.json`, `vectors.npy`, `config.json`), puis :
1. Vérifie qu'il y a autant de passages que de vecteurs. Sinon, les deux fichiers ne viennent pas du même découpage, et chaque texte serait rangé avec le vecteur d'un autre.
2. Supprime la collection existante et en crée une nouvelle. Si on ajoutait les passages à l'ancienne collection, ceux d'une version précédente du corpus resteraient dans la base, à côté des nouveaux (c'est le piège "réindexer après chaque changement" dont parle le sujet)
3. Ajoute les passages par lots de 1 000, car Chroma refuse les lots trop gros.

L'indexation des 2 757 passages prend quelques secondes : les vecteurs sont déjà calculés, il ne reste qu'à les ranger.

### 4.5 Recherche

Pour une question, la base renvoie les K passages les plus proches, avec leur score et leurs métadonnées. Trois points de conception méritent d'être détaillés.

#### Le même modèle que pour l'indexation, par construction

C'est le premier piège signalé par le sujet. Vectoriser les questions avec un autre modèle que les passages donne des résultats absurdes, car deux modèles ne placent pas les textes dans le même espace. Plutôt que de compter sur la vigilance de l'utilisateur, la recherche lit le nom du modèle dans les métadonnées de la collection, enregistré au moment de l'indexation, et charge celui-là.

#### Filtres facultatifs

On met en place des filtres optionnels sur la filière (`sector`) et sur le document (`source`). Ils seront utilisés à l'étape 5 pour équilibrer les sources.

#### Score calculé directement

Chroma renvoie une "distance" dont la définition dépend d'un réglage de la base (distance cosinus, euclidienne...) et de la version de Chroma. Le score est donc recalculé à partir des vecteurs renvoyés : c'est la similarité cosinus, de -1 à 1.

C'est là que notre astuce de l'étape 3.4 porte ses fruits. En ayant normalisé les vecteurs, ce score est simplement égal au produit scalaire des vecteurs. Plus le score est haut, plus le passage est proche de la question.

### 4.6 API REST

L'API est écrite avec FastAPI et servie par Uvicorn.

| Route | Rôle | Exemple de réponse |
|---|---|---|
| `POST /index` | range les passages de `data/vectors/` dans la base. | `{"indexed": 2757, "duration_s": ...}` |
| `GET /stats` | contenu de la base (nombre de passages, répartition par filière et par document, configuration) | `{"chunk_count": 2757, "model": "intfloat/multilingual-e5-small", ...}` |
| `POST /search` | les K passages les plus proches d'une question, avec leurs sources | `{"question": "...", "passages": [{"rank": 1, "score": ..., "text": "...", "source": "...", "page": ..., ...}]}` |

Exemple de requête de recherche :

```json
{"question": "Quelle est la puissance de l'usine marémotrice de la Rance ?", "k": 5, "sector": "hydraulique"}
```

Choix de conception :
- Le format des requêtes et des réponses est déclaré avec des classes Pydantic (`SearchRequest`, `Passage`...). FastAPI s'en sert pour vérifier chaque requête : une question vide ou un `k` hors de l'intervalle 1 à 50 reçoit une erreur 422 qui explique le problème. Ces classes génèrent aussi la documentation de `/docs`.
- Une recherche lancée avant toute indexation trouve une base vide. Elle reçoit une erreur 409 ("la requête est valide, mais l'état du serveur ne permet pas d'y répondre") avec le message "la base est vide : lancer l'indexation".
- Le modèle d'embedding est chargé une seule fois, au démarrage du serveur, et non à chaque requête.

### 4.7 Contrôle

`python -m neurolex.retrieval.evaluate` pose les 10 questions de validation à la base et affiche le rang du premier passage pertinent, à côté du rang obtenu à l'étape 3 pour la même configuration (`comparison.json`). Les deux doivent être identiques : la base ne fait que ranger les vecteurs, elle ne doit pas dégrader la recherche.

Résultat :

| Question | Rang (base Chroma) | Rang (étape 3) | Meilleur passage renvoyé | Score |
|---|---|---|---|---|
| Q1 | 1 | 1 | sdes_enr_2025_resultats.html | 0,926 |
| Q2 | 1 | 1 | sdes_enr_2024_donnees_definitives.html | 0,921 |
| Q3 | 3 | 3 | wikipedia_energie_eolienne_en_france.html | 0,913 |
| Q4 | 9 | 9 | sdes_tableau_de_bord_eolien_t4_2024.html | 0,877 |
| Q5 | absent | absent | panorama_electricite_renouvelable_2024.pdf | 0,912 |
| Q6 | 2 | 2 | ae_avis_ppe3.pdf | 0,915 |
| Q7 | 1 | 1 | ecologie_biogaz.html | 0,919 |
| Q8 | 10 | 10 | ppe3_projet_consultation_2025.pdf | 0,863 |
| Q9 | 1 | 1 | wikipedia_usine_maremotrice_rance.txt | 0,918 |
| Q10 | 2 | 2 | wikipedia_parc_eolien_mer_saint_nazaire.txt | 0,914 |

Le "rang" est la position du premier passage pertinent parmi les 10 premiers. "absent" signifie qu'aucun des 10 ne l'est. Les rangs sont identiques à ceux de l'étape 3 pour les 10 questions, l'index approximatif de Chroma ne perd donc aucun passage pertinent.

On peut noter quelques remarques, qui serviront à l'étape 5 :

- Le meilleur passage n'est pas toujours le pertinent, mais il vient souvent du bon document. Pour Q5, la recherche renvoie en tête le bon document (`panorama_electricite_renouvelable_2024.pdf`), mais pas le passage qui contient "33,9 %". Pour Q4, le passage en tête vient d'une autre source qui parle du même sujet (le tableau de bord éolien du SDES plutôt que le bilan RTE).
- Les scores sont très serrés (entre 0,86 et 0,93), y compris quand le passage n'est pas pertinent. Après m'être renseigné, il s'avère que c'est un comportement connu des modèles e5. Un score seul ne permet pas de savoir si la base contient la réponse. Il faudra s'en souvenir pour la question hors corpus Q0.
- Q8 tombe sur un passage de la PPE alors que la réponse est dans le rapport de présentation du décret. Avec 1 321 passages sur 2 757, la filière "politique" (dont la PPE) occupe beaucoup de place dans les résultats, mais les filtres par filière et par source de `/search` permettent de la contourner.

## Étape 5 : recherche sémantique et RAG

### 5.1 Objectif de l'étape

L'étape 5 est l'étape la plus importante de ce projet car c'est elle qui implémente le principe du RAG (Retrieval-Augmented Generation) : le modèle ne puise pas dans ses connaissances, qui peuvent être fausses ou dépassées, mais dans les documents du corpus. Elle s'appuie donc sur le travail de l'étape 4, qui trouve les passages proches d'une question. Un LLM exécuté en local rédige une réponse à partir de ces passages, et cite ceux qu'il a utilisés.

Pour une question, le pipeline (`neurolex/rag/pipeline.py`) enchaîne cinq étapes :
1. **Recherche** des passages les plus proches dans la base (étape 4).
2. **Sélection** : on écarte les passages dont le score est trop faible.
3. **Prompt** : les passages sont numérotés et placés dans un prompt avec une consigne stricte.
4. **Génération** : le LLM local rédige la réponse.
5. **Sources** : on repère les numéros cités dans la réponse, pour afficher les documents et les pages correspondants.

Le code est rangé dans un nouveau dossier `neurolex/rag/` qui contient :
- `llm.py` (appel du LLM)
- `pipeline.py` (les cinq étapes)
- `evaluate.py` (évaluation)

### 5.2 Le LLM local : Ollama

Le LLM tourne avec **Ollama**, un logiciel libre qui télécharge des modèles ouverts et les exécute sur la machine. Il les expose par une petite API HTTP locale (`http://localhost:11434`). Rien ne sort de l'ordinateur, et une fois le modèle téléchargé, tout fonctionne hors ligne.

On appelle cette API avec `urllib`, comme pour les téléchargements de l'étape 1. Il n'y a qu'une seule requête à envoyer (`POST /api/chat`), et l'écrire nous-mêmes permet de voir exactement ce qui est envoyé au modèle.

Deux réglages sont fixés dans `llm.py` :
- **Température 0.** La température règle la part d'aléatoire dans le choix des mots. À 0, le modèle prend toujours le mot le plus probable. La même question donne la même réponse, et on évite la "créativité" quand il s'agit de restituer des chiffres.
- **Contexte de 4 096 tokens.** C'est la quantité de texte que le modèle peut lire en une fois. Si le prompt la dépasse, Ollama le tronque sans prévenir. Avec 5 passages de 800 caractères, le prompt fait environ 1 500 tokens, donc la marge est très large.

Si Ollama n'est pas lancé ou si le modèle demandé n'est pas installé, `llm.py` lève une erreur qui dit quoi faire ("lancer Ollama", "lancer `ollama pull gemma3:4b`"), et l'API la renvoie avec le code 503 (Service Unavailable).

### 5.3 Choix du modèle

Le choix est contraint par ma machine. J'utilise un PC portable avec 16 Go de RAM et une carte graphique RTX 3050 Laptop avec 4 Go de VRAM. Un modèle compressé en 4 bits occupe environ 0,6 Go par milliard de paramètres, plus la mémoire du contexte. Quand il ne tient pas dans la VRAM, Ollama place le reste en RAM et le fait calculer par le processeur, ce qui est plus lent.

Deux modèles ont été retenus pour comparaison :

| Modèle | Éditeur | Paramètres | Taille téléchargée | Intérêt |
|---|---|---|---|---|
| `gemma3:4b` | Google | 4 milliards | 3,3 Go | Multilingue, le plus rapide des deux |
| `ministral-3:8b` | Mistral AI | 8 milliards | 6,0 Go | Entreprise française, a priori meilleur en français, mais plus lent |

Même `gemma3:4b` ne tient pas entièrement dans les 4 Go : `ollama ps` indique une répartition de 54 % sur le processeur et 46 % sur la carte graphique. Malgré tout, il reste le plus performant. Sur nos questions, il répond au moins aussi bien que `ministral-3:8b`, respecte mieux les consignes de forme, et il est deux fois et demie plus rapide (section 5.8).

### 5.4 Le prompt

Le prompt est en deux parties. Les consignes (message system, `SYSTEM_PROMPT` dans `pipeline.py`) sont :

```
Tu es un assistant qui répond à des questions sur les énergies renouvelables en France, à partir d'extraits de documents.

Règles à respecter :
1. Réponds uniquement à partir des passages du contexte. N'utilise jamais tes propres connaissances.
2. Si les passages ne permettent pas de répondre à la question, réponds seulement : "Je ne sais pas d'après les documents."
3. Après chaque information, cite entre crochets le numéro du passage d'où elle vient, par exemple [2].
4. Reprends les chiffres et les unités exactement comme ils sont écrits dans les passages.
5. Réponds en français, en quelques phrases au plus.
```

Le message de l'utilisateur contient les passages numérotés, puis la question :

```
Contexte :

[1] Usine marémotrice de la Rance (wikitexte) (Wikipédia)
L'usine marémotrice de la Rance est ...

[2] Panorama de l'électricité renouvelable 2024 (SER, RTE, Enedis, Agence ORE), page 45
...

Question : Quelle est la puissance installée de l'usine marémotrice de la Rance ?
```

Choix de conception :
- **Les règles sont numérotées et courtes.** Les petits modèles suivent mieux une liste de consignes simples qu'un paragraphe.
- **La phrase de refus est imposée mot pour mot.** On peut ainsi détecter un refus automatiquement (`is_refusal()`), ce qui sert à l'évaluation et servira à l'interface.
- **Chaque passage a un en-tête** avec le titre du document, l'éditeur, la page (pour les PDF) et la section. Le modèle sait d'où vient chaque information, et il peut distinguer un chiffre de RTE d'un chiffre de Wikipédia.
- **La règle 4 sur les chiffres** répond à un risque propre à notre corpus. Les réponses sont presque toujours des valeurs chiffrées, et un modèle a tendance à les arrondir ou à changer d'unité.

### 5.5 Sélection des passages

Trois réglages décident des passages donnés au LLM (en tête de `pipeline.py`) :

- **`K = 5` passages.** Trop peu, et le passage utile risque de manquer. Trop, et le modèle se perd et répond plus lentement. À l'étape 3, 7 questions sur 10 avaient un passage pertinent dans les 5 premiers.
- **Un seuil de score `MIN_SCORE = 0.80`.** Les passages en dessous sont écartés, et si aucun ne l'atteint, le système répond "je ne sais pas" sans appeler le LLM. Avec le modèle e5, tous les scores sont élevés, même pour des passages hors sujet. Le seuil n'écarte donc que les passages vraiment éloignés, et c'est la consigne du prompt qui doit gérer la question hors corpus Q0.
- **Une limite de passages par document (`MAX_PER_SOURCE`).** Les documents de la PPE représentent 46 % des passages et risquent d'occuper tout le contexte. Avec une limite de 2, par exemple, on garde au plus 2 passages d'un même document et on va chercher les suivants plus loin dans les résultats. Elle est désactivée : la mesure ci-dessous montre qu'elle ne change rien sur nos questions.

La première partie de `python -m neurolex.rag.evaluate` compare ces réglages sans appeler le LLM. Pour chaque réglage, elle compte les questions dont le contexte contient un passage pertinent. Sans lui, le LLM ne peut pas trouver la réponse. Elle affiche aussi le score du meilleur passage de chaque question, y compris Q0, pour régler le seuil.

Résultat :

**Score du meilleur passage.**
La question hors corpus Q0 obtient 0,877, autant que Q4 (0,877) et plus que Q8 (0,863). Les autres questions vont de 0,912 à 0,926. Aucun seuil ne peut donc écarter Q0 sans écarter aussi Q8. `MIN_SCORE = 0.80` est conservé comme simple garde-fou contre une question sans aucun rapport avec le corpus, mais c'est bien la consigne du prompt qui doit gérer Q0.

**Contexte utile selon les réglages :**
| Passages | Limite par document | Contexte utile | Questions manquées |
|---|---|---|---|
| 3 | aucune | 7/10 | Q4, Q5, Q8 |
| 5 | aucune | 7/10 | Q4, Q5, Q8 |
| 5 | 2 | 7/10 | Q4, Q5, Q8 |
| 8 | aucune | 7/10 | Q4, Q5, Q8 |

Le réglage ne change rien. Pour Q4, Q5 et Q8, le passage pertinent est trop loin dans les résultats (rang 9, absent et rang 10 à l'étape 4). Passer de 5 à 8 passages ne suffit pas à l'atteindre. La limite par document n'aide pas non plus : pour Q4 et Q5, ce n'est pas la PPE qui occupe le contexte, mais d'autres documents de bilan qui parlent du même sujet.

On garde donc 5 passages, sans limite par document. 3 passages suffiraient pour ces questions, mais une réponse s'appuie souvent sur plusieurs passages voisins (Q7 en cite trois), et 8 allongeraient le prompt, donc la réponse, sans rien apporter.

Cette mesure est un peu pessimiste. Pour Q8, le passage n°2 du décret contient la réponse écrite "100 kW" et non "100 kWc". Il n'est donc pas compté comme pertinent, mais les deux modèles y ont trouvé la bonne réponse.

### 5.6 Les sources de la réponse

Le LLM cite les passages par leur numéro, par exemple "240 MW [1]". La fonction `cited_numbers()` retrouve ces numéros dans la réponse. Elle ignore les numéros qui ne correspondent à aucun passage, qu'un modèle peut inventer. La réponse renvoie ensuite deux listes :

- `sources` : les passages cités avec leur fichier, leur page et leur URL. C'est ce que l'interface de l'étape 6 affichera sous la réponse.
- `passages` : tous les passages donnés au LLM, pour pouvoir vérifier ce qu'il avait sous les yeux.

### 5.7 La route `/chat`

`POST /chat` reçoit une question et, en option, le nombre de passages `k` (de 1 à 10), un filtre sur la filière ou le document, et le modèle à utiliser. Exemple :

```json
{"question": "Quelle est la puissance installée de l'usine marémotrice de la Rance ?", "k": 5}
```

Elle renvoie la réponse, le modèle utilisé, un booléen `refused` (le système a-t-il répondu qu'il ne savait pas ?), les sources citées, les passages donnés au LLM, la durée et la vitesse de génération.

Les erreurs sont explicites : 409 si la base est vide, 503 si Ollama ne répond pas ou si le modèle n'est pas installé, 422 si la requête est mal formée.

### 5.8 Évaluation

La seconde partie de `python -m neurolex.rag.evaluate` fait répondre chaque modèle aux 11 questions de `questions.csv`, avec les réglages par défaut. Pour chaque réponse, elle vérifie :

- **Si la réponse est bonne** : elle doit contenir le chiffre attendu, tiré de la colonne `excerpt`, ou être un refus pour Q0.
- **Si les sources attendues ont bien été utilisées** : un des passages cités doit venir du bon document.

Ces vérifications automatiques sont approximatives, une réponse peut contenir le bon chiffre dans une phrase fausse. Les réponses complètes sont donc affichées et enregistrées dans `data/rag/evaluation.json` pour être relues.

Résultat de la vérification automatique :

| Modèle | Réponses justes | Bonne source citée | Durée moyenne | Vitesse |
|---|---|---|---|---|
| `gemma3:4b` | 8/11 | 8/10 | 9,0 s | 16,9 tokens/s |
| `ministral-3:8b` | 8/11 | 8/10 | 15,4 s | 6,6 tokens/s |

Après relecture des réponses (`data/rag/evaluation.json`) :

| Question | `gemma3:4b` | `ministral-3:8b` |
|---|---|---|
| Q0 (hors corpus) | refus correct | refus correct |
| Q1 | juste (15,8 %) | arrondi à 16 %, malgré la règle 4 |
| Q2 | juste | juste |
| Q3 | faux : 24,3 GW au total (c'est la puissance du solaire) | juste (23,5 GW et 1,5 GW) |
| Q4 | juste mais incomplet : le photovoltaïque, +5 GW, sans les 24,3 et 22,9 GW | faux : l'éolien en mer aurait dépassé l'éolien terrestre |
| Q5 | faux : deux chiffres voisins (éolien seul, énergie primaire) | faux, mais signale que le chiffre demandé n'est pas donné |
| Q6 | juste (la réponse commence par une phrase tronquée) | juste |
| Q7 | juste | juste |
| Q8 | juste (100 kW) | juste (100 kW) |
| Q9 | juste | juste |
| Q10 | juste | juste |

Après relecture, `gemma3:4b` donne 9 réponses justes sur 11 et `ministral-3:8b` 8 sur 11. La vérification automatique s'est trompée une fois : elle compte faux le Q4 de `gemma3:4b`, qui est juste mais ne reprend pas le chiffre attendu.

J'en retiens que :

- Les deux modèles refusent bien la question hors corpus.
- Les erreurs viennent surtout de la recherche.
- Plusieurs sources se contredisent légitimement.
- `ministral-3:8b` suit moins bien les consignes de forme.
- `gemma3:4b` est deux fois et demie plus rapide.

On retient donc `gemma3:4b` comme modèle par défaut. On aurait pu retoucher le prompt pour que le modèle refuse quand aucun passage ne répond exactement (le cas de Q5), mais on l'aurait ajusté sur les 10 mêmes questions qui servent à l'évaluer, et rien ne garantit que l'effet se généraliserait. On s'en tient au prompt de départ.

### 5.9 Limites

- **Le LLM ne voit que 5 passages.** Si le passage utile n'est pas dans les 5 premiers (Q4, Q5 et Q8 à l'étape 3), le modèle ne peut pas répondre correctement. Au mieux il refuse, au pire il répond avec un chiffre voisin.
- **Pas de mémoire de la conversation.** Chaque question est traitée seule. Une question de suivi comme "et en 2023 ?" n'est pas comprise.
- **La vérification des citations est partielle.** On vérifie qu'un passage cité vient du bon document, pas que l'information citée s'y trouve réellement.
- **Temps de réponse.** Sur cette machine, une partie du modèle tourne sur le processeur, et une réponse prend plusieurs secondes. Le premier appel est plus long, car Ollama doit d'abord charger le modèle en mémoire.
- **Quand la réponse n'est pas dans le contexte, le modèle ne refuse pas toujours.** Il répond alors avec un chiffre voisin, présenté comme la réponse (Q5).

## Étape 6 : interface web

### 6.1 Objectif de l'étape

Donner au système une interface graphique utilisable. Une zone de dialogue pour poser ses questions, et, sous chaque réponse, les sources exactes (fichier et page) des passages cités. L'utilisateur doit pouvoir vérifier d'où vient chaque information.

L'interface se lance avec l'API :

```bash
uvicorn neurolex.api.app:app --reload
```

puis s'ouvre à l'adresse `http://127.0.0.1:8000`.

### 6.2 Structure du site

Pour cette étape, j'ai préféré rester sur une page web classique, le but du projet ne reposant pas vraiment sur la qualité du site web. FastAPI sert directement les fichiers de l'interface, il n'y a qu'un seul serveur à lancer. La conversation reste simplement en mémoire dans la page. Cela me laisse aussi la main sur l'affichage, ce qui permet par exemple de rendre les citations `[1]` cliquables.

Les fichiers sont dans `neurolex/web/` :
- `index.html` (la structure de la page)
- `style.css` (l'apparence)
- `app.js` (les appels à l'API et l'affichage)

Côté API, deux routes s'ajoutent dans `app.py` :
- `GET /` renvoie la page, dont les fichiers sont servis sous `/web/`.
- `GET /models` liste les modèles installés dans Ollama, pour le choix du modèle.

### 6.3 L'interface

![Interface de NeuroLex](interface.png)

Le style est volontairement sobre, et pour m'amuser, j'ai décidé de partir sur un rendu typique de Windows 95, reflétant le côté quelque peu rustique de ce projet.

- **La zone de dialogue** est au centre. Il y a le fil de la discussion, puis un champ de saisie. Pendant que le LLM rédige, un message d'attente s'affiche, et la barre d'état compte les secondes. Comme les réponses peuvent mettre du temps à venir, il faut montrer que quelque chose se passe.
- **La réponse** s'affiche avec ses citations cliquables. Un clic sur `[1]` fait défiler jusqu'à la source n°1 et la surligne. "Je ne sais pas" est affiché en gris et en italique, pour qu'on ne le confonde pas avec une vraie réponse.
- **Le bloc "Sources"**, sous la réponse, donne pour chaque passage cité :
  - le titre du document et son éditeur
  - le nom du fichier, la page et la section
  - le score de similarité
  - un lien vers le document en ligne
  - l'extrait cité
  Si la réponse ne cite aucun passage, un avertissement le signale.
- **Le bloc "Passages donnés au LLM"** montre tout ce que le modèle avait sous les yeux, y compris les passages qu'il n'a pas cités.
- **Le panneau de gauche** contient les réglages de la recherche. On peut changer le nombre de passages, mettre un filtre par filière et un filtre par document. Les listes sont remplies au chargement à partir de `GET /stats`, chaque filière avec son nombre de passages. On y choisit aussi le modèle. Ces réglages sont transmis tels quels à `POST /chat`.

### 6.4 Gestion des erreurs

Chaque appel à l'API passe par une même fonction (`apiRequest()` dans `app.js`), qui transforme toute erreur en message lisible, affiché à la place de la réponse.

| Situation | Message affiché |
|---|---|
| Ollama arrêté ou modèle non installé (503) | le message de l'API, par exemple "Ollama ne répond pas… : vérifier qu'Ollama est lancé" |
| Base vide (409) | le message de l'API, aussi affiché dans le panneau "Base" |
| Requête invalide (422) | "Requête invalide" et la liste des problèmes |
| API arrêtée | "L'API ne répond pas : vérifier que uvicorn est lancé" |

Le bouton "Envoyer" est désactivé pendant qu'une réponse est en cours, pour ne pas envoyer deux questions à la fois.

### 6.5 Limites

- **Pas de mémoire de la conversation.** L'historique est affiché, mais chaque question est traitée seule. Recharger la page efface la discussion.
- **Pas d'affichage progressif.** La réponse s'affiche d'un bloc quand elle est complète. Ollama sait envoyer la réponse mot par mot, ce qui rendrait l'attente moins longue, mais il faudrait adapter la route `/chat` et l'interface.
- **Le lien `#page=N`** fonctionne avec les lecteurs de PDF intégrés aux navigateurs, mais pas toujours si le site d'origine force le téléchargement du fichier.

## Étape 7 : module de dataviz

### 7.1 Objectif de l'étape

Ajouter au mode conversationnel un mode analytique. On calcule des indicateurs sur le corpus et sur la base vectorielle, puis on les montre sous forme de graphiques interactifs dans un onglet "Analyse" de l'interface. Chaque graphique répond à une question posée au corpus.

### 7.2 Choix des outils

| Outil | Avantages | Inconvénients |
|---|---|---|
| Plotly | Graphiques interactifs tout faits | À charger depuis Internet (ce qui est contraire au principe "100 % local") ou à ajouter au projet (ce qui voudrait dire le retélécharger à chaque changement de corpus ou de méthode...) |
| Matplotlib | Référence en Python | Ajoute une dépendance en plus. |
| SVG dessiné par la page | Aucune dépendance, même style que l'interface, interactivité simple | Il faut écrire nous-mêmes le code |

J'ai choisi de dessiner les graphiques moi-même en SVG, le format de dessin vectoriel des navigateurs. Nos graphiques sont simples (barres, camemberts, un histogramme, un nuage de points, un tableau), et quelques fonctions suffisent à les tracer (`web/charts.js`, environ 400 lignes avec les commentaires). En plus, cela nous permet d'ajouter de l'interactivité, avec des infobulles par exemple.

Pour les calculs, numpy suffit. Les données tiennent dans quelques listes, pandas n'apporterait rien de plus.

### 7.3 Calcul des indicateurs

Les indicateurs sont calculés par `neurolex/analytics/indicators.py`, à partir des textes nettoyés de l'étape 2 (`data/clean/`) et des passages et vecteurs de l'étape 3 (`data/vectors/`). Le calcul prend moins de 2 secondes et on peut le lancer de deux manières :

- En ligne de commande, `python -m neurolex.analytics.indicators` affiche un résumé et enregistre tout dans `data/analytics/indicators.json`.
- Par l'API, la route `GET /analytics` renvoie les mêmes indicateurs. Ils sont calculés au premier appel puis gardés en mémoire, et recalculés si la base est reconstruite par `POST /index`.

Côté interface, `web/analysis.js` demande les indicateurs à la première ouverture de l'onglet "Analyse" et construit les graphiques avec les fonctions de `web/charts.js`. L'onglet affiche les graphiques et quelques métriques brutes (médiane, part du plus long document, variance conservée...).

### 7.4 Interprétation des graphiques

On va ici chercher à répondre à plusieurs questions en regardant les graphiques listés dans notre nouvelle section Analyse.

![Section Analyse](analyse.png)

#### 1. Le corpus est-il varié ?
![Composition par Format](composition_par_format.png)

En nombre de documents, oui. 9 PDF, 9 HTML, 4 TXT et 3 DOCX. En nombre de mots, beaucoup moins. Les PDF font 65,5 % du texte, les DOCX 1 %.

#### 2. Un document écrase-t-il les autres ?
![Volume par Document](volume_par_document.png)

Oui. Le projet de PPE 3 fait 90 825 mots, soit 36,9 % du corpus à lui seul, et les cinq plus longs documents en font les trois quarts. À l'autre bout, les tableaux de bord du SDES et les projets de décret font 500 à 700 mots. 

C'est pour cela que la filière "politique" prend autant de place, comme constaté aux étapes 4 et 5. Plus un document a de passages, plus il a de chances d'en placer parmi les plus proches d'une question.

#### 3. Toutes les filières sont-elles couvertes ?
![Passages par Filière](passages_par_filiere.png)

Oui, mais de façon inégale. La filière "politique" regroupe 47,9 % des passages, la géothermie 68 passages et les bioénergies 53 (1,9 %). La filière bioénergies ne compte qu'un seul document, la page du ministère sur le biogaz.

#### 4. Le découpage est-il sain ?
![Taille des Passages](taille_des_passages.png)

Oui. La médiane est de 690 caractères pour une taille visée de 800, et 42 % des passages font entre 700 et 800 caractères. Ils sont un peu en dessous de la cible parce qu'on coupe toujours à la fin d'une phrase.

Seuls 24 passages (0,9 %) font moins de 200 caractères, le plus souvent des fins de section. Les 124 passages au-delà de 800 caractères commencent par la reprise du passage précédent (le chevauchement), suivie d'une phrase longue.

#### 5. Chaque document parle-t-il bien de sa filière ?
![Mots Clés par thématique](mots_cles.png)

Pour chaque document, on compte les occurrences de 12 mots-clés de la thématique (éolien, solaire, hydraulique, biogaz, géothermie, nucléaire...) pour 1 000 mots, et la case est d'autant plus foncée que la fréquence est élevée. Les variantes sont reconnues par des expressions régulières ("éolien" compte aussi "éoliennes"). On y lit trois choses.

- **Les documents d'une filière ont bien leur colonne foncée.** Biogaz pour la page sur le biogaz (24,7 pour 1 000 mots), géothermie pour l'article sur la géothermie (18,9), "marémotrice" pour l'usine de la Rance (6,2).
- **Les documents de la PPE parlent un peu de tout.** Leurs cases sont claires mais rarement vides. Ils couvrent toutes les filières, sans en privilégier une.
- **Il y a une exception.** Le projet d'arrêté sur les études d'impact "éolien terrestre et méthanisation" ne contient jamais le mot "éolien". Le texte désigne les installations par leur rubrique réglementaire, la n°2980, "production d'électricité à partir de l'énergie mécanique du vent", qui regroupe des "aérogénérateurs". Une recherche par mots-clés sur "éolien" ne trouverait pas ce document, alors que la recherche sémantique peut le rapprocher de l'éolien par le sens.

#### 6. Le nettoyage a-t-il laissé du bruit ?
![Mots les plus fréquents](mots_frequents.png)

Non. Une fois retirés les mots vides ("de", "les", "pour"...), les plus fréquents sont production, énergie, France, chaleur, électricité, consommation, TWh... Ce sont tous des termes du sujet.

#### 7. Les filières forment-elles des groupes dans l'espace des vecteurs ?

Les 2 757 vecteurs de 384 dimensions sont projetés sur deux dimensions par une analyse en composantes principales (ACP), calculée avec numpy. L'ACP cherche les deux directions selon lesquelles les vecteurs varient le plus. Ces deux directions ne conservent que 9,8 % et 5,5 % de la variance. La carte est donc une vue très simplifiée.

![Carte des passages](carte_passages.png)

Trois zones se détachent.
- **À droite, un bloc gris**, celui de la PPE. Sur les 1 153 points les plus à droite, 925 viennent du projet de PPE et 204 de l'avis de l'Autorité environnementale sur la PPE.
- **En bas, un bloc rouge**, la chaleur. C'est un seul document, le panorama de la chaleur renouvelable du SER.
- **En haut à gauche... le reste**. L'éolien, le solaire, l'hydraulique et l'électricité se mélangent.

Les vecteurs distinguent autant le genre du document (texte de politique énergétique, panorama statistique, article encyclopédique, etc.) que sa filière. Les groupes les plus nets correspondent à de gros documents au vocabulaire propre.

### 7.5 Interactions

Comme j'ai codé moi-même les graphiques, j'ai pu implémenter des interactions plutôt pratiques.

- **Survol.** Chaque barre, part, case et point affiche son détail. Nombre exact, part en pourcentage, nombre brut d'occurrences, extrait du passage...
- **Clic sur un document.** Dans le graphique des volumes, le tableau des mots-clés ou la carte, un clic revient à la conversation avec ce document comme filtre de recherche.
- **Légende de la carte.** Chaque filière a une case à cocher pour la masquer ou l'afficher, ce qui permet de voir où se placent les petites filières sous les grosses.

## Étape 8 : finalisation

### 8.1 Objectif de l'étape

Consolider le projet avant la restitution. Il s'agit de tester la chaîne complète avec les questions de validation, d'écrire un README qu'une personne extérieure peut suivre seule, de nettoyer le code et de préparer la démonstration.

### 8.2 Tests automatiques

Les tests sont écrits avec **pytest**, l'outil de référence en Python. Il suffit d'écrire des fonctions `test_...` qui contiennent des `assert`, et pytest les trouve et les lance tout seul. Ils sont dans le dossier `tests/` et se lancent avec `python -m pytest`. **pytest** n'est pas nécessaire au fonctionnement de l'application, il est donc listé à part, dans `requirements-dev.txt`.

| Fichier | Ce qui est testé | Tests |
|---|---|---|
| `test_corpus.py` | détection du format (PDF, DOCX, HTML, texte, binaire inconnu), validation de `sources.csv` (nom de fichier dangereux, extension incohérente, URL en http, colonne vide), et validité du vrai `sources.csv` | 12 |
| `test_parse.py` | `clean()` (césures, espaces spéciales, apostrophes et ligatures, défauts des PDF, phrases coupées, tableaux), réparation de l'encodage, conversion du wikitexte (modèles imbriqués, liens, titres, références) | 16 |
| `test_chunk.py` | découpage : taille et chevauchement, coupure entre deux phrases, une section ferme un passage, page retenue, passages trop courts écartés, texte vide | 9 |
| `test_rag.py` | lecture des citations (`[1, 3]`, numéros inventés), détection d'un refus, construction du prompt, vérification des chiffres (`15.8` et `15,8`, `1 243` et `1243`, "44" absent de "1443") | 9 |
| `test_indicators.py` | indicateurs de l'onglet Analyse calculés sur de petites données construites à la main | 5 |

Les 51 tests passent en moins d'une seconde. J'ai fait le choix de ne tester que des fonctions qui n'ont besoin ni du réseau, ni des modèles, ni d'Ollama. Ainsi, les tests sont rapides et donnent toujours le même résultat, et on peut les lancer après chaque modification.

Ils protègent surtout les règles de nettoyage et de découpage, qui ont souvent été retouchées au fil du projet et dont une erreur passerait inaperçue jusqu'aux réponses du RAG. L'écriture des tests a d'ailleurs révélé une erreur dans un test lui-même (une ligature mal placée dans le texte d'entrée), jamais dans le code testé.

Ce qui demande les modèles ou Ollama est vérifié par la recette, ci-dessous.

### 8.3 Recette de bout en bout

`python -m neurolex.recette` vérifie toute la chaîne, en passant par l'API comme le fait l'interface web. L'API doit être lancée dans une autre fenêtre. Le script enchaîne six vérifications :

1. la base est remplie (`GET /stats`)
2. le modèle par défaut est installé dans Ollama (`GET /models`)
3. la recherche renvoie 5 passages (`POST /search`)
4. le RAG répond aux 11 questions de validation (`POST /chat`). Pour chacune, on vérifie que la réponse contient le chiffre attendu et cite le bon document, ou, pour Q0, que le système refuse de répondre
5. les indicateurs de l'onglet Analyse sont disponibles, et comptent autant de passages que la base (`GET /analytics`)
6. l'interface web est servie (`GET /`)

Le détail des réponses est enregistré dans `data/rag/recette.json`.

Résultat :

| Vérification | Résultat |
|---|---|
| Base vectorielle (`GET /stats`) | ok, 2 757 passages |
| LLM local (`GET /models`) | ok, `gemma3:4b` installé |
| Recherche (`POST /search`) | ok |
| Indicateurs (`GET /analytics`) | ok, cohérents avec la base |
| Interface web (`GET /`) | ok |
| Réponses justes (vérification automatique) | 7/10 |
| Réponses justes (après relecture) | 8/10 |
| Bonne source citée | 8/10 |
| Question hors corpus refusée | oui |
| Temps de réponse moyen | 8,1 s (7,2 s sans la première question, pendant laquelle Ollama charge le modèle) |

Les réponses sont presque identiques à celles de l'évaluation de l'étape 5, ce qui confirme que le système est stable d'un lancement à l'autre. Comme à l'étape 5, la vérification automatique compte faux Q4, dont la réponse est juste ("le photovoltaïque, +5 GW") mais ne reprend pas le chiffre attendu. Les deux vraies erreurs restent Q3, où le modèle présente la puissance du solaire (24,3 GW) comme celle de l'éolien, et Q5, dont le passage qui contient la réponse n'est pas dans le contexte.

### 8.4 Documentation et nettoyage

- **Le README** a été réécrit pour une personne qui découvre le projet. Il contient une présentation, un schéma de l'architecture, l'installation pas à pas sous Windows (environnement virtuel, bibliothèques, Ollama, construction de la base), l'utilisation de l'interface et de l'API, les tests, et les problèmes connus. Le détail étape par étape est resté dans ce rapport.
- **Le code a été relu avec ruff**, un analyseur de code Python, à la recherche d'imports inutiles, de variables non définies et d'erreurs courantes. Il n'a rien trouvé de bloquant. Seule correction : les erreurs HTTP de l'API sont maintenant levées avec `raise ... from error`, ce qui garde la trace de l'erreur d'origine dans les journaux du serveur. Le JavaScript a été vérifié de la même façon avec ESLint.
- **Un scénario de démonstration** est prêt dans `docs/demo.md`.

## Fonctionnement du système complet

Le système fonctionne en deux temps. La **construction** se fait une fois, en ligne de commande. Elle transforme les documents en une base de passages vectorisés. L'**utilisation** se fait à chaque question, à travers l'API et l'interface web.

### Construction de la base

```mermaid
flowchart LR
    A[sources.csv<br>25 documents] -->|corpus.download| B[data/raw/<br>fichiers bruts]
    B -->|preprocessing.parse| C[data/clean/<br>textes nettoyés]
    C -->|embedding.chunk| D[data/vectors/<br>2 757 passages<br>et leurs vecteurs]
    D -->|retrieval.index| E[(Base Chroma)]
```

1. **Téléchargement** (étape 1). Chaque document de `sources.csv` est téléchargé. Son format réel est vérifié et son empreinte est notée dans `corpus.lock.json`.
2. **Extraction et nettoyage** (étape 2). Le texte est extrait selon le format (pypdf, BeautifulSoup, python-docx, convertisseur de wikitexte), puis normalisé par `clean()`. Les titres de sections et les pages des PDF sont conservés.
3. **Découpage et vectorisation** (étape 3). Chaque document est découpé en passages d'environ 800 caractères, coupés entre deux phrases, avec 150 caractères de chevauchement. Chaque passage, précédé du titre de son document et de sa section, est transformé en un vecteur de 384 nombres par le modèle `multilingual-e5-small`.
4. **Indexation** (étape 4). Les passages, leurs vecteurs et leurs métadonnées (document, page, section, filière) sont rangés dans la base Chroma.

### Parcours d'une question

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant W as Interface web
    participant A as API FastAPI
    participant E as Modèle e5-small
    participant C as Base Chroma
    participant L as LLM (Ollama)
    U->>W: pose une question
    W->>A: POST /chat
    A->>E: vectorise la question
    E-->>A: vecteur de 384 nombres
    A->>C: 5 passages les plus proches
    C-->>A: passages et métadonnées
    A->>L: consignes + passages numérotés + question
    L-->>A: réponse avec citations [n]
    A-->>W: réponse, sources citées, passages
    W-->>U: réponse et sources cliquables
```

Prenons l'exemple de la question Q9, "Quelle est la puissance installée de l'usine marémotrice de la Rance ?".

1. **L'interface** envoie la question à `POST /chat`, avec les réglages du panneau de gauche.
2. **L'API** fait transformer la question en vecteur par le même modèle d'embedding que les passages, préfixée par "query: " comme l'exige e5.
3. **La base Chroma** renvoie les 5 passages dont le vecteur est le plus proche. Ici, les 5 viennent de l'article Wikipédia sur l'usine de la Rance, avec des scores de 0,92 à 0,88. Le passage en tête contient "240 MW".
4. **Le pipeline RAG** construit le prompt. Il contient les consignes (répondre seulement à partir des passages, citer leurs numéros, dire "je ne sais pas" sinon, etc.), puis les 5 passages numérotés de [1] à [5], chacun avec son titre, sa page et sa section, et enfin la question.
5. **Le LLM local** rédige la réponse : "La puissance installée de l'usine marémotrice de la Rance est de 240 MW [1]."
6. **L'API** repère la citation [1] dans la réponse et renvoie le passage correspondant comme source, avec son fichier, son URL et son extrait. Elle renvoie aussi les 5 passages donnés au LLM.
7. **L'interface** affiche la réponse. La citation [1] y est cliquable, et le bloc "Sources" donne le document, le fichier et un lien vers l'article en ligne.

L'onglet "Analyse" suit un chemin plus court. `GET /analytics` lit les fichiers des étapes 2 et 3, calcule les indicateurs une fois et les garde en mémoire, puis l'interface les dessine en SVG.

## Évaluation et limites

### Bilan des mesures

| Étape | Mesure | Résultat |
|---|---|---|
| 2. Nettoyage | Réponse de chaque question présente dans le texte nettoyé | 10/10 |
| 3. Recherche (calcul exact) | Hit@1, Hit@5, MRR | 4/10, 7/10, 0,55 |
| 4. Recherche (base Chroma) | Rangs identiques à ceux de l'étape 3 | 10/10 |
| 5. RAG (`gemma3:4b`, après relecture) | Réponses justes, question hors corpus refusée | 9/11 |
| 8. Tests automatiques | Tests réussis | 51/51 |
| 8. Recette | Réponses justes (après relecture), bonnes sources, refus de Q0 | 8/10, 8/10, oui |

### Ce qui fonctionne bien

- **Les sources sont traçables.** Chaque réponse cite les passages utilisés, et l'interface donne pour chacun le document, la page et un lien vers l'original. On peut vérifier chaque chiffre.
- **Le système sait dire qu'il ne sait pas.** La question hors corpus (Q0) est refusée, alors que la base lui donne quand même des passages proches du sujet (prix des appels d'offres, coût du soutien aux énergies renouvelables).
- **Tout tourne en local**, sur un ordinateur portable avec 4 Go de mémoire graphique, en une dizaine de secondes par réponse.
- **La chaîne est reproductible.** Les documents sont téléchargés depuis `sources.csv`, leurs empreintes sont vérifiées, et chaque étape se relance par une commande.

### Limites

- **La qualité des réponses est bornée par la recherche.** Pour 3 questions sur 10 (Q4, Q5, Q8), le passage qui contient la réponse n'est pas dans les 5 premiers. Le LLM ne peut alors pas répondre correctement, et il ne refuse pas toujours. Il donne parfois un chiffre voisin, ce qui est le principal risque du système.
- **Le corpus est déséquilibré.** Le projet de PPE 3 fait 37 % des mots et la filière "politique" près de la moitié des passages. Ses passages remontent souvent dans les résultats, au détriment de documents plus précis.
- **Les vecteurs regroupent autant le genre du document que son sujet** (section 7.4). Une question formulée avec le vocabulaire de la planification attire les passages de la PPE.
- **Plusieurs sources donnent des chiffres différents pour une même grandeur.** Par exemple, le SDES et RTE donnent 23,5 GW et 22,9 GW pour l'éolien terrestre, avec des périmètres différents. Le système cite sa source, mais ne signale pas le désaccord.
- **Pas de mémoire de la conversation.** Chaque question est traitée seule.

### Pistes d'amélioration

- **Rééquilibrer le corpus.** Découper la PPE par chapitre en documents distincts, ou ajouter des documents dans les filières peu couvertes (bioénergies, géothermie).
- **Reclassement (reranker).** Un second modèle, plus précis mais plus lent, réordonne les 20 ou 30 premiers passages avant d'en garder 5.
- **Recherche hybride.** Combiner la recherche par vecteurs avec une recherche par mots-clés (BM25), efficace sur les chiffres, les sigles et les termes techniques. Elle aiderait sans doute pour Q4 et Q8.
- **Affichage progressif** de la réponse (streaming) et **mémoire de la conversation**, pour le confort d'utilisation.
- **Plus de questions de validation**, écrites sans regarder les résultats, pour une évaluation plus fiable. Un outil comme Ragas permettrait aussi d'évaluer automatiquement la fidélité des réponses aux passages.
