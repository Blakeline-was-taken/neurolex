# Scénario de démonstration

Environ 7 minutes. L'objectif est de montrer une réponse sourcée, un refus, l'intérêt des filtres, le mode analytique, puis la qualité du projet (tests et recette).

## Avant la démonstration

1. Fermer les applications gourmandes en mémoire graphique.
2. Vérifier qu'Ollama tourne (`ollama list` doit afficher `gemma3:4b`).
3. Dans un premier terminal, à la racine du projet et avec l'environnement virtuel activé : `uvicorn neurolex.api.app:app`.
4. Ouvrir `http://127.0.0.1:8000` et **poser une première question pour rien**. Ollama charge le modèle en mémoire à la première question (une vingtaine de secondes), autant que ce ne soit pas devant le jury.
5. Garder un second terminal ouvert à la racine du projet, pour les tests.

## Déroulé

### 1. Présentation (30 secondes)

La thématique (énergies renouvelables en France, données 2024 et PPE 3), le corpus (25 documents publics, 4 formats), et le schéma de l'architecture du README : documents, nettoyage, passages, vecteurs, base Chroma, API, LLM local, interface.

### 2. Une réponse sourcée (1 minute)

Poser la question :

> Quelle est la puissance installée de l'usine marémotrice de la Rance ?

- La réponse donne 240 MW et cite `[1]`.
- Cliquer sur `[1]` : la page descend jusqu'à la source et la surligne.
- Montrer le bloc "Sources" (document, fichier, extrait) et ouvrir le lien vers l'article.
- Déplier "Passages donnés au LLM" : on voit exactement ce que le modèle avait sous les yeux.

### 3. Une question où la source compte (1 minute)

> Quelle était la puissance du parc éolien français à la fin de 2024, sur terre et en mer ?

Le SDES donne 23,5 GW d'éolien terrestre, RTE 22,9 GW, avec des périmètres différents. Les deux chiffres sont justes, et c'est la source citée qui permet de savoir lequel on lit.

### 4. Une question hors corpus (30 secondes)

> Quel est le prix du kWh d'électricité nucléaire fixé pour 2027 ?

Le système répond "Je ne sais pas d'après les documents.", affiché en gris. Il ne complète pas avec ses propres connaissances, alors que la base lui a quand même donné des passages proches du sujet (prix des appels d'offres, coût du soutien aux renouvelables).

### 5. Les filtres (1 minute)

> Jusqu'à quelle puissance une installation photovoltaïque sur bâtiment peut-elle encore bénéficier de l'obligation d'achat après la réforme des seuils ?

Sans filtre, les passages de la PPE occupent le contexte. Choisir ensuite le document `rapport_presentation_decret_seuils_oa.docx` dans le panneau de gauche et reposer la question : les 5 passages viennent maintenant du texte qui contient la réponse (moins de 100 kWc), au lieu d'un seul.

### 6. Le mode analytique (1 minute 30)

Ouvrir l'onglet "Analyse".

- **Volume par document** : le projet de PPE fait 37 % du corpus à lui seul, c'est ce qui explique l'étape précédente.
- **Carte des passages** : décocher puis recocher "politique" pour montrer le bloc de la PPE à droite, et "chaleur" pour le bloc rouge du bas. Les vecteurs regroupent autant le genre du document que sa filière.
- **Mots-clés** : le projet d'arrêté "éolien" ne contient jamais le mot "éolien" (il parle de "rubrique 2980" et d'"aérogénérateurs"), un bon argument pour la recherche sémantique.
- Cliquer sur un document dans un graphique : retour à la conversation, avec ce document comme filtre.

### 7. La qualité du projet (1 minute)

Dans le second terminal :

```powershell
python -m pytest
```

51 tests en moins d'une seconde. Puis montrer le bilan de la recette (`python -m neurolex.recette`, lancé à l'avance car il prend quelques minutes) et la page `http://127.0.0.1:8000/docs` de l'API.

## En cas de problème

- **Ollama ne répond pas (erreur 503)** : relancer Ollama depuis le menu Démarrer, ou montrer la recherche seule avec `POST /search` sur la page `/docs`, qui n'a pas besoin du LLM.
- **Réponse très lente** : rappeler que le modèle tourne en partie sur le processeur (4 Go de mémoire graphique), puis passer à l'onglet "Analyse" en attendant.
- **Rien ne marche** : les captures de `docs/` (`interface.png`, `analyse.png`, `carte_passages.png`) et les sections 5.8 et 7.4 du rapport.

## Questions probables

- **Pourquoi e5-small ?** C'est le meilleur des modèles comparés sur nos 10 questions, et il est assez léger pour tourner sur un portable.
- **Pourquoi gemma3:4b et pas un modèle plus gros ?** Sur nos questions, `ministral-3:8b` ne répond pas mieux, suit moins bien les consignes et met deux fois et demie plus de temps.
- **Pourquoi pas Streamlit ou Plotly ?** Une page servie par l'API elle-même évite un second serveur et toute dépendance, et laisse la main sur l'affichage, comme les citations cliquables.
- **Quelle est la principale limite ?** La recherche. Quand le bon passage n'est pas dans les 5 premiers, le LLM répond parfois avec un chiffre voisin au lieu de refuser.
