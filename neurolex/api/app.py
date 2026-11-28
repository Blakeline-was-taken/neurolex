"""
API REST de NeuroLex (étapes 4 et 5).

uvicorn neurolex.api.app:app --reload

FastAPI génère une page à http://127.0.0.1:8000/docs qui documente chaque route et permet de la tester depuis le navigateur.

Routes :
- POST /index  : range les passages de data/vectors/ dans la base (avec "rebuild": true, relance d'abord tout le pipeline)
- GET  /stats  : contenu de la base (nombre de passages, répartition, modèle)
- POST /search : passages les plus proches d'une question, avec leurs sources
- POST /chat   : réponse rédigée par le LLM local à partir des passages, avec les sources citées (étape 5)
- GET  /models : modèles installés dans Ollama, et modèle par défaut (étape 6)
- GET  /analytics : indicateurs sur le corpus, pour l'onglet Analyse de l'interface (étape 7)
- GET  /       : interface web (étape 6), dont les fichiers sont servis sous /web/
"""

import time

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from neurolex.analytics.indicators import compute_indicators
from neurolex.rag import llm
from neurolex.rag.pipeline import answer_question
from neurolex.retrieval.store import StoreNotIndexedError, VectorStore


# Dossier de l'interface web (neurolex/web/)
WEB_DIR = Path(__file__).resolve().parent.parent / "web"

# Indicateurs sur le corpus, calculés au premier appel de GET /analytics puis gardés en mémoire
indicators_cache = None

# Une seule instance de la base car on ne charge le modèle d'embedding qu'une fois
store = VectorStore()


@asynccontextmanager
async def lifespan(app):
    """On charge le modèle d'embedding au démarrage et à l'arrêt du serveur si la base est déjà remplie."""
    if store.collection_exists():
        store.load_model()
    yield


app = FastAPI(
    title="NeuroLex RAG",
    description="Recherche sémantique dans un corpus sur les énergies renouvelables en France.",
    lifespan=lifespan,
)

# Les fichiers de l'interface (HTML, CSS, JavaScript) sont servis tels quels sous /web/ (/web/app.js, /web/style.css, ...)
app.mount("/web", StaticFiles(directory=WEB_DIR), name="web")


# ---------------------------------------------------------------------------
# Format des requêtes et des réponses
#
# Ces classes décrivent le JSON attendu et renvoyé par chaque route.
# FastAPI s'en sert pour vérifier les requêtes et pour générer la documentation de /docs.
# (une requête mal formée reçoit une erreur 422 détaillée) 
# ---------------------------------------------------------------------------

class IndexRequest(BaseModel):
    rebuild: bool = Field(False, description="Relancer d'abord l'extraction du texte et le découpage (environ 3 minutes)")


class IndexResponse(BaseModel):
    indexed: int = Field(description="Nombre de passages indexés")
    duration_s: float = Field(description="Durée totale, en secondes")


class SearchRequest(BaseModel):
    question: str = Field(min_length=1, description="La question, en langage naturel")
    k: int = Field(5, ge=1, le=50, description="Nombre de passages à renvoyer")
    sector: str | None = Field(None, description="Restreindre à une filière (eolien, solaire, politique...)")
    source: str | None = Field(None, description="Restreindre à un document (nom de fichier de sources.csv)")


class Passage(BaseModel):
    rank: int
    id: str
    score: float = Field(description="Similarité cosinus avec la question (de -1 à 1)")
    text: str
    source: str
    title: str
    publisher: str
    sector: str
    format: str
    url: str
    page: int | None = Field(None, description="Page du PDF (absente pour les autres formats)")
    section: str


class SearchResponse(BaseModel):
    question: str
    passages: list[Passage]


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, description="La question, en langage naturel")
    k: int = Field(5, ge=1, le=10, description="Nombre de passages donnés au LLM")
    sector: str | None = Field(None, description="Restreindre à une filière (eolien, solaire, politique...)")
    source: str | None = Field(None, description="Restreindre à un document (nom de fichier de sources.csv)")
    model: str = Field(llm.DEFAULT_MODEL, description="Modèle Ollama qui rédige la réponse")


class ChatPassage(Passage):
    number: int = Field(description="Numéro du passage dans le prompt")


class ModelsResponse(BaseModel):
    default: str = Field(description="Modèle utilisé quand la requête n'en précise pas")
    installed: list[str] = Field(description="Modèles installés dans Ollama")


class ChatResponse(BaseModel):
    question: str
    answer: str
    model: str
    refused: bool = Field(description="Vrai si le système a répondu qu'il ne savait pas")
    sources: list[ChatPassage] = Field(description="Passages cités dans la réponse")
    passages: list[ChatPassage] = Field(description="Tous les passages donnés au LLM")
    duration_s: float = Field(description="Durée totale, en secondes")
    tokens_per_s: float | None = Field(None, description="Vitesse de génération du LLM")


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.post("/index", response_model=IndexResponse)
def index(request: IndexRequest | None = None):
    """Range les passages et les vecteurs de data/vectors/ dans la base, en remplaçant son contenu."""
    start = time.perf_counter()

    # Reconstruction complète : extraction du texte (étape 2) puis découpage et vectorisation (étape 3).
    if request is not None and request.rebuild:
        # Ces librairies ne servent qu'ici donc on les importe à ce moment-là
        from neurolex.embedding import chunk
        from neurolex.preprocessing import parse

        parse.main()
        chunk.main()

    count = store.index()

    # Les passages ont pu changer, donc les indicateurs seront recalculés au prochain appel de GET /analytics
    global indicators_cache
    indicators_cache = None
    return IndexResponse(indexed=count, duration_s=round(time.perf_counter() - start, 1))


@app.get("/stats")
def stats():
    """Contenu de la base (nombre de passages, répartition par filière et par document, configuration utilisée)."""
    try:
        return store.stats()
    except StoreNotIndexedError as error:
        # 409 Conflict : la requête est valide, mais l'état du serveur ne permet pas d'y répondre
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.post("/search", response_model=SearchResponse)
def search(request: SearchRequest):
    """Renvoie les k passages les plus proches de la question, du plus proche au moins proche."""
    try:
        passages = store.search(request.question, k=request.k, sector=request.sector, source=request.source)
    except StoreNotIndexedError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    return SearchResponse(question=request.question, passages=passages)


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """Répond à la question à partir des passages les plus proches, en citant ses sources."""
    try:
        result = answer_question(
            store,
            request.question,
            k=request.k,
            sector=request.sector,
            source=request.source,
            model=request.model,
        )
    except StoreNotIndexedError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except llm.LLMError as error:
        # 503 Service Unavailable, le service dont dépend la route (Ollama) n'est pas disponible
        raise HTTPException(status_code=503, detail=str(error)) from error

    return ChatResponse(**result)


@app.get("/models", response_model=ModelsResponse)
def models():
    """Modèles installés dans Ollama, pour le choix du modèle dans l'interface."""
    try:
        installed = llm.installed_models()
    except llm.LLMError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    return ModelsResponse(default=llm.DEFAULT_MODEL, installed=installed)


@app.get("/", include_in_schema=False)
def home():
    """Page d'accueil : l'interface web. Elle n'apparaît pas dans la documentation de /docs, ce n'est pas une route de l'API."""
    return FileResponse(WEB_DIR / "index.html")


@app.get("/analytics")
def analytics():
    """
    Indicateurs sur le corpus (composition, volume, taille des passages, mots-clés, projection des vecteurs).
    Ils ne dépendent que des fichiers des étapes 2 et 3 et sont calculés une seule fois, au premier appel.
    """
    global indicators_cache

    if indicators_cache is None:
        try:
            indicators_cache = compute_indicators()
        except FileNotFoundError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    return indicators_cache
