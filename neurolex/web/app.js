/*
    Logique de l'interface web (étape 6).

    Au chargement, la page remplit les réglages à partir de l'API (GET /stats pour les filières et les documents, GET /models pour les modèles).
    À chaque question, elle appelle POST /chat et affiche la réponse, les sources citées et les passages donnés au LLM.

    Chaque question est traitée seule par l'API, sans mémoire des précédentes.
*/


// ---------------------------------------------------------------------------
// Éléments de la page
// ---------------------------------------------------------------------------

const conversation = document.getElementById("conversation");
const questionForm = document.getElementById("question-form");
const questionInput = document.getElementById("question");
const sendButton = document.getElementById("send-button");
const kInput = document.getElementById("k");
const kValue = document.getElementById("k-value");
const sectorSelect = document.getElementById("sector");
const sourceSelect = document.getElementById("source");
const modelSelect = document.getElementById("model");
const statsBox = document.getElementById("stats");
const statusBar = document.getElementById("status-bar");

// Numéro du prochain message, pour donner des identifiants uniques aux sources de chaque réponse
let messageCount = 0;


// ---------------------------------------------------------------------------
// Appels à l'API
// ---------------------------------------------------------------------------

/*
    Envoie une requête à l'API et renvoie sa réponse JSON.
    En cas d'échec, lève une erreur dont le message est lisible par l'utilisateur.
*/
async function apiRequest(method, path, body) {
    const options = { method: method, headers: {} };
    if (body !== undefined) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(body);
    }

    // fetch() échoue seulement si le serveur ne répond pas du tout
    let response;
    try {
        response = await fetch(path, options);
    } catch (error) {
        throw new Error("L'API ne répond pas : vérifier que uvicorn est lancé.");
    }

    // Le corps de la réponse est du JSON, sauf pour une erreur interne du serveur (500), qui renvoie du texte
    let data;
    try {
        data = await response.json();
    } catch (error) {
        data = { detail: response.statusText };
    }

    // Réponse d'erreur (409, 422, 503...), l'API explique le problème dans le champ "detail"
    if (!response.ok) {
        throw new Error(formatErrorDetail(response.status, data.detail));
    }
    return data;
}

/*
    Met en forme le champ "detail" d'une erreur de l'API.
    C'est un texte pour nos erreurs (409, 503), mais une liste d'erreurs pour les erreurs de validation (422).
*/
function formatErrorDetail(status, detail) {
    if (Array.isArray(detail)) {
        const messages = [];
        for (const item of detail) {
            messages.push(item.msg);
        }
        return `Requête invalide (${status}) : ${messages.join(", ")}`;
    }
    return `Erreur ${status} : ${detail}`;
}


// ---------------------------------------------------------------------------
// Remplissage des réglages au chargement de la page
// ---------------------------------------------------------------------------

/* Ajoute une option à une liste déroulante. */
function addOption(select, value, text) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = text;
    select.appendChild(option);
}

/* Contenu de la base (résumé dans le panneau, filières et documents dans les filtres). */
async function loadStats() {
    try {
        const stats = await apiRequest("GET", "/stats");

        statsBox.textContent = `${stats.chunk_count} passages, ${Object.keys(stats.by_source).length} documents.`
            + ` Modèle d'embedding : ${stats.model}.`;

        // Filières et documents, avec leur nombre de passages
        for (const [sector, count] of Object.entries(stats.by_sector)) {
            addOption(sectorSelect, sector, `${sector} (${count})`);
        }
        const sources = Object.keys(stats.by_source).sort();
        for (const source of sources) {
            addOption(sourceSelect, source, source);
        }
    } catch (error) {
        // Base vide (409) ou API arrêtée
        statsBox.textContent = error.message;
        statsBox.classList.add("error");
    }
}

/* Modèles installés dans Ollama, le modèle par défaut présélectionné. */
async function loadModels() {
    try {
        const models = await apiRequest("GET", "/models");

        for (const model of models.installed) {
            addOption(modelSelect, model, model);
        }

        // Le modèle par défaut est proposé même s'il n'est pas installé
        if (!models.installed.includes(models.default)) {
            addOption(modelSelect, models.default, `${models.default} (non installé)`);
        }
        modelSelect.value = models.default;
    } catch (error) {
        // Ollama arrêté, on ne peut pas lister les modèles
        addOption(modelSelect, "", "(Ollama injoignable)");
        statusBar.textContent = error.message;
    }
}


// ---------------------------------------------------------------------------
// Affichage des messages
// ---------------------------------------------------------------------------

/* Ajoute un message vide au fil de discussion et le renvoie. */
function addMessage(className, author) {
    // Le texte d'accueil disparaît au premier message
    const hint = conversation.querySelector(".hint");
    if (hint) {
        hint.remove();
    }

    const message = document.createElement("div");
    message.className = `message ${className}`;

    const authorLine = document.createElement("div");
    authorLine.className = "author";
    authorLine.textContent = author;
    message.appendChild(authorLine);

    conversation.appendChild(message);
    return message;
}

/* Fait défiler la discussion jusqu'en bas, pour voir le dernier message. */
function scrollToBottom() {
    conversation.scrollTop = conversation.scrollHeight;
}

/*
    Lien vers le document d'origine d'un passage.
    Pour un PDF, "#page=N" à la fin de l'adresse demande au lecteur de PDF du navigateur de l'ouvrir à la bonne page.
*/
function documentUrl(passage) {
    if (passage.format === "pdf" && passage.page !== null) {
        return `${passage.url}#page=${passage.page}`;
    }
    return passage.url;
}

/*
    Construit l'affichage d'un passage : numéro, titre, fichier, page, score, lien vers le document et extrait.
    `elementId` permet d'y accéder quand on clique sur sa citation (null pour les passages qui ne sont pas cités).
*/
function renderPassage(passage, elementId) {
    const block = document.createElement("div");
    block.className = "source";
    if (elementId !== null) {
        block.id = elementId;
    }

    // Première ligne : [1] Titre (éditeur)
    const titleLine = document.createElement("div");
    const title = document.createElement("b");
    title.textContent = `[${passage.number}] ${passage.title}`;
    titleLine.appendChild(title);
    titleLine.appendChild(document.createTextNode(` (${passage.publisher})`));
    block.appendChild(titleLine);

    // Deuxième ligne : fichier, page, section, score, lien
    let location = `Fichier : ${passage.source}`;
    if (passage.page !== null) {
        location += `, page ${passage.page}`;
    }
    if (passage.section) {
        location += `, section \"${passage.section}\"`;
    }
    location += ` - score ${passage.score.toFixed(3)} - `;

    const locationLine = document.createElement("div");
    locationLine.textContent = location;
    const link = document.createElement("a");
    link.href = documentUrl(passage);
    link.target = "_blank";    // ouvre le document dans un nouvel onglet
    link.textContent = "ouvrir le document";
    locationLine.appendChild(link);
    block.appendChild(locationLine);

    // Extrait : le texte du passage
    const excerpt = document.createElement("blockquote");
    excerpt.textContent = passage.text;
    block.appendChild(excerpt);

    return block;
}

/*
    Affiche le texte de la réponse, en rendant cliquables les citations [1], [1, 3]...
    Un clic sur une citation fait défiler jusqu'à la source correspondante et la surligne.
*/
function renderAnswerText(answer, citedNumbers, messageId) {
    const container = document.createElement("div");
    container.className = "answer-text";

    // Même motif que cited_numbers() dans rag/pipeline.py.
    const citationPattern = /\[([\d,;\s]+)\]/g;
    let position = 0;

    for (const match of answer.matchAll(citationPattern)) {
        // Texte qui précède la citation, ajouté tel quel
        container.appendChild(document.createTextNode(answer.slice(position, match.index)));

        // Chaque numéro devient un lien s'il correspond à une source citée
        container.appendChild(document.createTextNode("["));
        const numbers = match[1].split(/[,;]/);
        numbers.forEach((part, i) => {
            const number = parseInt(part.trim(), 10);
            if (i > 0) {
                container.appendChild(document.createTextNode(", "));
            }

            if (citedNumbers.includes(number)) {
                const link = document.createElement("a");
                link.href = "#";
                link.className = "citation";
                link.textContent = number;
                link.addEventListener("click", (event) => {
                    event.preventDefault();    // le lien ne doit pas recharger la page
                    highlightSource(`${messageId}-source-${number}`);
                });
                container.appendChild(link);
            } else {
                container.appendChild(document.createTextNode(part.trim()));
            }
        });
        container.appendChild(document.createTextNode("]"));

        position = match.index + match[0].length;
    }

    // Texte après la dernière citation
    container.appendChild(document.createTextNode(answer.slice(position)));
    return container;
}

/* Fait défiler jusqu'à une source et la surligne quelques secondes. */
function highlightSource(elementId) {
    const element = document.getElementById(elementId);
    if (!element) {
        return;
    }
    element.scrollIntoView({ behavior: "smooth", block: "center" });
    element.classList.add("highlighted");
    setTimeout(() => element.classList.remove("highlighted"), 2000);
}

/* Affiche une réponse de POST /chat dans un message (texte, sources citées, passages donnés au LLM, mesures). */
function renderAnswer(message, result) {
    messageCount += 1;
    const messageId = `message-${messageCount}`;

    if (result.refused) {
        message.classList.add("refused");
    }

    // Numéros des passages cités
    const citedNumbers = [];
    for (const source of result.sources) {
        citedNumbers.push(source.number);
    }

    // Texte de la réponse
    message.appendChild(renderAnswerText(result.answer, citedNumbers, messageId));

    // Bloc des sources citées (pas de bloc pour un refus).
    if (!result.refused) {
        const sourcesBlock = document.createElement("div");
        sourcesBlock.className = "sources";

        const heading = document.createElement("b");
        heading.textContent = "Sources";
        sourcesBlock.appendChild(heading);

        if (result.sources.length === 0) {
            const warning = document.createElement("div");
            warning.textContent = "La réponse ne cite aucun passage : elle est à vérifier.";
            sourcesBlock.appendChild(warning);
        }
        for (const source of result.sources) {
            sourcesBlock.appendChild(renderPassage(source, `${messageId}-source-${source.number}`));
        }
        message.appendChild(sourcesBlock);
    }

    // Tous les passages donnés au LLM, dans un bloc repliable (<details> est replié par défaut)
    if (result.passages.length > 0) {
        const details = document.createElement("details");
        const summary = document.createElement("summary");
        summary.textContent = `Passages donnés au LLM (${result.passages.length})`;
        details.appendChild(summary);
        for (const passage of result.passages) {
            details.appendChild(renderPassage(passage, null));
        }
        message.appendChild(details);
    }

    // Mesures : modèle, durée, vitesse
    let measures = `${result.model} - ${result.duration_s.toFixed(1)} s`;
    if (result.tokens_per_s !== null) {
        measures += ` - ${result.tokens_per_s.toFixed(1)} tokens/s`;
    }
    const measuresLine = document.createElement("div");
    measuresLine.className = "details-line";
    measuresLine.textContent = measures;
    message.appendChild(measuresLine);
}


// ---------------------------------------------------------------------------
// Envoi d'une question
// ---------------------------------------------------------------------------

async function sendQuestion(event) {
    // Sans ça, le formulaire rechargerait la page
    event.preventDefault();

    const question = questionInput.value.trim();
    if (question === "") {
        return;
    }

    // La question apparaît dans le fil de discussion, le champ est vidé
    const questionMessage = addMessage("question", "Vous");
    const questionText = document.createElement("div");
    questionText.textContent = question;
    questionMessage.appendChild(questionText);
    questionInput.value = "";

    // Message de la réponse, en attente. Le bouton est désactivé pour ne pas envoyer deux questions à la fois.
    const answerMessage = addMessage("answer", "NeuroLex");
    const waiting = document.createElement("div");
    waiting.textContent = "Recherche des passages et rédaction de la réponse...";
    answerMessage.appendChild(waiting);
    sendButton.disabled = true;
    scrollToBottom();

    // Compteur de secondes dans la barre d'état
    const start = Date.now();
    const timer = setInterval(() => {
        const seconds = Math.round((Date.now() - start) / 1000);
        statusBar.textContent = `Le LLM rédige la réponse... ${seconds} s`;
    }, 1000);

    // Corps de la requête. Les filtres vides ("(toutes)", "(tous)") sont envoyés comme null.
    const body = {
        question: question,
        k: parseInt(kInput.value, 10),
        sector: sectorSelect.value || null,
        source: sourceSelect.value || null,
    };
    if (modelSelect.value) {
        body.model = modelSelect.value;
    }

    // Appel à l'API, puis affichage de la réponse ou de l'erreur
    try {
        const result = await apiRequest("POST", "/chat", body);
        waiting.remove();
        renderAnswer(answerMessage, result);
        statusBar.textContent = "Prêt";
    } catch (error) {
        waiting.textContent = error.message;
        waiting.classList.add("error");
        statusBar.textContent = "Erreur";
    } finally {
        // Arrêt du compteur, bouton réactivé
        clearInterval(timer);
        sendButton.disabled = false;
        questionInput.focus();
        scrollToBottom();
    }
}


// ---------------------------------------------------------------------------
// Démarrage
// ---------------------------------------------------------------------------

// Le curseur affiche sa valeur à côté de son libellé
kInput.addEventListener("input", () => {
    kValue.textContent = kInput.value;
});

questionForm.addEventListener("submit", sendQuestion);

loadStats();
loadModels();
questionInput.focus();
