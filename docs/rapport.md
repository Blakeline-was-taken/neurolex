# NeuroLex RAG : Rapport de projet

**Thématique :** Les énergies renouvelables en France

Ce rapport décrit, étape par étape, ce qui a été construit et pourquoi chaque choix a été fait.

## Sommaire

1. [Étape 1 : cadrage, corpus et stratégie d'ingestion](#étape-1--cadrage-corpus-et-stratégie-dingestion)
2. Étape 2 : parsing et prétraitement (à venir)
3. Étape 3 : chunking et vectorisation (à venir)
4. Étape 4 : base vectorielle et API REST (à venir)
5. Étape 5 : recherche sémantique et RAG (à venir)
6. Étape 6 : interface web (à venir)
7. Fonctionnement du système complet (à venir)
8. Évaluation et limites (à venir)

## Étape 1 : Cadrage, corpus et stratégie d'ingestion

### 1.1 Objectif de l'étape

- Choisir une thématique
- Réunir un corpus de 20 à 50 documents dans des formats variés (PDF, HTML, DOCX, TXT)
- Écrire 10 questions de validation
- Organiser un dépôt Git propre

### 1.2 Thématique et périmètre

**Phrase de délimitation :**

> Les énergies renouvelables en France : état du parc et de la production (données 2024) et objectifs fixés par la troisième programmation pluriannuelle de l'énergie (PPE 3, horizon 2030-2035).

On exclus de ce corpus les énergies non renouvelables (nucléaire, fossiles), sauf quand un document les cite pour comparaison. On ne parlera aussi que de la France, et pas des autres pays. Enfin, on se concentrera plutôt sur la situation récente (données 2024, parfois 2023) et sur les objectifs de la PPE 3, le tout afin d'éviter d'avoir un sujet trop large.

### 1.3 Constitution du corpus

#### Critères de sélection

Chaque document a été retenu s'il remplissait les quatre conditions suivantes :

1. **Fiable** : Un éditeur identifiable, de préférence public (ministère, SDES, Autorité environnementale) ou acteur de référence du secteur (RTE, Syndicat des énergies
   renouvelables). Wikipédia est utilisée pour les articles de synthèse sur des installations précises.
2. **Lien direct et stable** : L'URL pointe vers le document lui-même, pas vers une page qui contient le lien, permettant ainsi d'automatiser le téléchargement.
3. **Texte extractible** : Pas de PDF scanné, bien sûr. Le texte doit pouvoir être lu par le modèle.
4. **Pertinent** : Chaque document concerne au moins une filière renouvelable en France ou la politique qui l'encadre.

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
Les documents Word publiés directement sur Internet sont rares. Les institutions publient presque tout en PDF. Bien que j'aurai pu convertir certains pdf en docx moi-même, il se trouve que le site des consultations publiques du ministère est une exception : les projets de textes y sont souvent publiés en `.docx`. Ces trois documents sont de vrais fichiers Word, pas des conversions faites par moi, ce qui est un plus.

**Pourquoi du wikitexte pour les TXT ?**
C'était le moyen le plus simple d'avoir des fichiers textes sans avoir à faire de conversion. Wikipédia fournit le texte source de chaque article en texte brut si on ajoute `action=raw` à l'url. Ça nous permets d'avoir un fichier texte servi par l'éditeur, comme pour les autres formats. Il contient la syntaxe wiki, mais c'est un détail que je pourrais nettoyer à l'étape 2.

**Pourquoi le projet de PPE 3 et pas le texte final ?**
La PPE 3 a été adoptée par le décret n°2026-76 du 12 février 2026. Le document consolidé est publié sur Légifrance, mais je n'en ai pas trouvé de lien direct stable vers un fichier. Le corpus contient donc la version soumise à consultation en mars 2025, plus le document qui récapitule les changements apportés après la concertation.

#### Licences

La colonne `licence` a été remplie en lisant les mentions légales de chaque site (lien en pied de page, rubrique "propriété intellectuelle" ou "réutilisation") :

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

En dehors du problème assez évident du poids, c'est aussi plus simple pour éviter les problèmes de droits. Pointer vers la source officielle évite de les redistribuer. De plus, faire ainsi nous permets de garantir une meilleure traçabilité, car `sources.csv` se doit de donner le bon lien pour que le document associé puisse être extrait. C'est donc pratique pour savoir d'où vient chaque document, quand il a été consulté et sous quelle licence.

#### `sources.csv` : la référence du corpus

Une ligne par document, avec 8 colonnes :

| Colonne | Rôle |
|---|---|
| `fichier` | nom du fichier dans `data/raw/`, et identifiant du document dans tout le pipeline |
| `format` | `pdf`, `html`, `docx` ou `txt` : décide quel lecteur utiliser à l'étape 2 |
| `filiere` | éolien, solaire, hydraulique... : servira à filtrer les recherches et à la dataviz (étape 7) |
| `titre`, `editeur` | affichage des sources sous chaque réponse (étape 6) |
| `url` | adresse de téléchargement |
| `date_acces` | date de vérification du lien |
| `licence` | conditions de réutilisation |

#### Le script `neurolex/download.py`

Commande : `python -m neurolex.download`. Il lit et valide `sources.csv`, télécharge les documents manquants, vérifie le contenu et mets à jour `corpus.lock.json` avec l'empreinte SHA-256, la taille et la date de chaque document.

Choix techniques et justifications :

**Bibliothèques utilisées** :
  - `urllib` : effectuer les requêtes HTTP(S) et récupérer le contenu des documents
  - `csv` : lire et valider les lignes de `sources.csv`
  - `hashlib` : calculer l'empreinte SHA-256 de chaque document téléchargé
  - `concurrent.futures` : lancer plusieurs téléchargements en parallèle
  - `truststore` : utiliser le magasin de certificats du système pour vérifier les connexions HTTPS

**Pourquoi détecter le format par le contenu et non par l'extension ou l'en-tête HTTP ?**
Un lien mort ou une bannière de cookies renvoie souvent une page HTML avec un code 200. Sans ce contrôle un pdf pourrait en réalité contenir une page d'erreur, et le problème n'apparaîtrait qu'à l'étape 2.

**Nouvelles tentatives pour les erreurs passagères ?**
Certaines erreurs que l'on peut recevoir (HTTP 429, 500, 502, 503, 504, coupures réseau) sont passagères et peuvent généralement être contournées en ré-essayant simplement le téléchargement.

**Pourquoi 4 téléchargements en parallèle ?**
Parce que c'est nettement plus rapide qu'en séquentiel, sans surcharger les serveurs. Le script s'identifie avec un `User-Agent` explicite, comme Wikipédia le demande.

#### Utilité du `corpus.lock.json`

Les documents en ligne évoluent souvent. Le but de ce fichier de verrouillage versionné est de garder l'empreinte SHA-256 de chaque document au moment du téléchargement. Ainsi, au téléchargement suivant ou au contrôle, une empreinte différente est signalée, et on sait que les réponses du RAG peuvent changer et pourquoi. C'est le même principe que `package-lock.json` en JavaScript, pour ceux qui connaissent.

### 1.5 Contrôle du corpus : `neurolex/check.py`

Commande : `python -m neurolex.check`. Le script vérifie :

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

Le seuil de 200 mots nous permets de repérer les PDF scannés et les pages web générées en JavaScript dont le HTML téléchargé est presque vide. L'extraction de texte utilisée ici est volontairement simple (`pypdf` pour les PDF, la bibliothèque standard pour le reste). Elle sert seulement au contrôle. Le vrai parsing, plus soigné, est l'objet de l'étape 2.

### 1.6 Questions de validation

Les 10 questions sont dans `questions.md`. Elles ont été écrites selon quatre règles :
- Une seule réponse factuelle et vérifiable.
- Une formulation différente du texte source, pour tester la recherche par le sens et pas par mots-clés exacts
- Une répartition sur les quatre formats (HTML 4, PDF 3, DOCX 1, TXT 2) et sur plusieurs filières

Il y a également une question de contrôle hors corpus (Q0) pour vérifier à l'étape 5 que le modèle répond "je ne sais pas" au lieu d'inventer.

### 1.7 Organisation du dépôt

```
neurolex-rag/
├── neurolex/           # package Python contenant le code du projet
│   ├── corpus.py       #   fonctions partagées
│   ├── download.py     #   téléchargement du corpus
│   └── check.py        #   contrôle du corpus
├── docs/rapport.md     # rapport de projet (ce document)
├── data/raw/           # documents bruts
├── sources.csv         # référence du corpus
├── corpus.lock.json    # empreintes
├── questions.md        # questions de validation
├── requirements.txt    # librairies requises à l'exécution du code
└── .gitignore          # permets d'ignorer les pycache et surtout les données téléchargées
```

## Étape 2 : parsing et prétraitement

_À venir._

## Étape 3 : chunking et vectorisation

_À venir._

## Étape 4 : base vectorielle et API REST

_À venir._

## Étape 5 : recherche sémantique et RAG

_À venir._

## Étape 6 : interface web

_À venir._

## Fonctionnement du système complet

_À venir : schéma du pipeline, de la question de l'utilisateur à la réponse sourcée._
