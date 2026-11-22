"""
Étape 5 : appel du LLM local, servi par Ollama.

Ollama fait tourner le modèle sur la machine et l'expose par une petite API HTTP, sur le port 11434.

Utilisé par le pipeline RAG (rag/pipeline.py).
"""

import json
import urllib.error
import urllib.request


# Adresse du serveur Ollama
OLLAMA_URL = "http://localhost:11434"
# Modèle utilisé par défaut
DEFAULT_MODEL = "gemma3:4b"
# Température 0 : le modèle choisit toujours le mot le plus probable.
TEMPERATURE = 0
# Taille du contexte du modèle, en tokens (consignes + passages + question + réponse).
CONTEXT_LENGTH = 4096
# Délai maximal d'une réponse, en secondes.
TIMEOUT = 300


class LLMError(Exception):
    """Ollama ne répond pas, ou le modèle demandé n'est pas installé."""


def request_json(path, payload=None):
    """
    Envoie une requête à Ollama et renvoie sa réponse JSON.

    Sans `payload`, la requête est un GET
    Avec, c'est un POST dont le corps est `payload` en JSON.
    Les erreurs réseau sont transformées en LLMError, avec un message qui dit quoi faire.
    """
    url = OLLAMA_URL + path

    # Construction de la requête
    if payload is None:
        request = urllib.request.Request(url)
    else:
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})

    # Envoi et lecture de la réponse
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))

    # Ollama a répondu, mais avec une erreur (404 quand le modèle n'est pas installé)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        if error.code == 404 and payload is not None:
            model = payload.get("model")
            raise LLMError(f"le modèle {model} n'est pas installé : lancer ollama pull {model}") from error
        raise LLMError(f"erreur {error.code} renvoyée par Ollama : {detail}") from error

    # Ollama n'a pas répondu à temps (urlopen lève TimeoutError, parfois enveloppé dans une URLError)
    except TimeoutError as error:
        raise LLMError(f"Ollama n'a pas répondu en {TIMEOUT} s") from error

    # Ollama ne répond pas du tout : le plus souvent, il n'est pas lancé
    except urllib.error.URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise LLMError(f"Ollama n'a pas répondu en {TIMEOUT} s") from error
        raise LLMError(f"Ollama ne répond pas sur {OLLAMA_URL} : vérifier qu'Ollama est lancé") from error


def installed_models():
    """Noms des modèles installés dans Ollama (ceux de la commande ollama list)."""
    response = request_json("/api/tags")

    names = []
    for model in response["models"]:
        names.append(model["name"])
    return names


def chat(messages, model=DEFAULT_MODEL):
    """
    Envoie une conversation au modèle et renvoie sa réponse.

    `messages` est une liste de messages {"role": ..., "content": ...}, où le rôle est "system" (les consignes) ou "user" (la demande).
    Renvoie le texte de la réponse et quelques mesures (nombre de tokens du prompt et de la réponse, durée totale et vitesse de génération).
    """
    payload = {
        "model": model,
        "messages": messages,
        "stream": False, # Force Ollama à donner la réponse complète plutôt que mot par mot
        "options": {
            "temperature": TEMPERATURE,
            "num_ctx": CONTEXT_LENGTH,
        },
    }
    response = request_json("/api/chat", payload)

    # Mesures renvoyées par Ollama. Les durées sont en nanosecondes.
    answer_tokens = response.get("eval_count", 0)           # nombre de tokens générés
    generation_s = response.get("eval_duration", 0) / 1e9   # temps passé à les générer
    tokens_per_s = None
    if generation_s > 0:
        tokens_per_s = round(answer_tokens / generation_s, 1)

    return {
        "text": response["message"]["content"].strip(),
        "model": model,
        "prompt_tokens": response.get("prompt_eval_count"),
        "answer_tokens": answer_tokens,
        "duration_s": round(response.get("total_duration", 0) / 1e9, 1),
        "tokens_per_s": tokens_per_s,
    }
