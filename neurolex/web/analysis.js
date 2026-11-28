/*
    Mode analytique de l'interface web (étape 7).

    À la première ouverture de l'onglet Analyse, la page demande les indicateurs à GET /analytics et construit les graphiques.
    Les fonctions de dessin sont dans charts.js, les appels à l'API dans app.js.
    
    Un clic sur un document (barre, ligne du tableau, point du nuage) revient à la conversation avec ce document comme filtre de recherche.
*/


const analysisBox = document.getElementById("analysis");

// Vrai une fois les graphiques construits (ils ne sont chargés qu'une fois)
let analysisLoaded = false;


// ---------------------------------------------------------------------------
// Onglets
// ---------------------------------------------------------------------------

/* Affiche une vue ("conversation-view" ou "analysis-view") et masque l'autre. */
function showView(viewId) {
    for (const tab of document.querySelectorAll(".tab")) {
        tab.classList.toggle("active", tab.dataset.view === viewId);
    }
    for (const view of document.querySelectorAll(".view")) {
        view.hidden = view.id !== viewId;
    }

    if (viewId === "analysis-view" && !analysisLoaded) {
        loadAnalysis();
    }
}

/* Retourne à la conversation, avec un document comme filtre de recherche. */
function filterOnDocument(source) {
    sourceSelect.value = source;
    showView("conversation-view");
    statusBar.textContent = `Recherche limitée au document ${source}`;
    questionInput.focus();
}


// ---------------------------------------------------------------------------
// Construction de la page
// ---------------------------------------------------------------------------

/*
    Ajoute une section à la page. Un titre, une ligne de métriques, puis le graphique.
    Renvoie l'élément où dessiner le graphique.
*/
function addSection(title, metrics) {
    const section = document.createElement("fieldset");

    const legend = document.createElement("legend");
    legend.textContent = title;
    section.appendChild(legend);

    const metricsLine = document.createElement("p");
    metricsLine.className = "chart-metrics";
    metricsLine.textContent = metrics;
    section.appendChild(metricsLine);

    const body = document.createElement("div");
    section.appendChild(body);

    analysisBox.appendChild(section);
    return body;
}

/* Part en pourcentage, avec une décimale ("36,9"). */
function percent(part, total) {
    return formatShare(part, total);
}


// ---------------------------------------------------------------------------
// Les graphiques
// ---------------------------------------------------------------------------

/* 1. Composition du corpus par format, en nombre de documents et en nombre de mots. */
function renderFormats(indicators) {
    const summary = indicators.summary;

    const body = addSection(
        "1. Composition du corpus par format",
        `${summary.documents} documents, ${formatNumber(summary.words)} mots.`,
    );

    // Deux camemberts côte à côte
    const row = document.createElement("div");
    row.className = "charts-row";
    body.appendChild(row);

    const documentSlices = [];
    const wordSlices = [];
    indicators.by_format.forEach((format, i) => {
        documentSlices.push({ label: format.name, value: format.documents, color: PALETTE[i] });
        wordSlices.push({ label: format.name, value: format.words, color: PALETTE[i] });
    });
    pieChart(row, documentSlices, "En nombre de documents");
    pieChart(row, wordSlices, "En nombre de mots");
}

/* 2. Volume de chaque document, coloré par filière. */
function renderDocuments(indicators) {
    const documents = indicators.documents;
    const total = indicators.summary.words;
    const longest = documents[0];
    const shortest = documents[documents.length - 1];

    const body = addSection(
        "2. Volume par document (en mots)",
        `Le plus long : ${longest.source}, ${formatNumber(longest.words)} mots (${percent(longest.words, total)} %). Le plus court : ${shortest.source}, ${formatNumber(shortest.words)} mots.`,
    );

    const rows = [];
    for (const entry of documents) {
        rows.push({
            label: entry.title,
            value: entry.words,
            valueText: formatNumber(entry.words),
            color: sectorColor(entry.sector),
            tooltip: `${entry.title}\n${entry.source} (${entry.sector})\n${formatNumber(entry.words)} mots, ${entry.passages} passages`,
            onClick: () => filterOnDocument(entry.source),
        });
    }
    horizontalBarChart(body, rows);
}

/* 3. Répartition des passages par filière. */
function renderSectors(indicators) {
    const sectors = indicators.by_sector;
    const total = indicators.summary.passages;

    const body = addSection(
        "3. Passages par filière",
        `${sectors.length} filières, ${formatNumber(total)} passages.`,
    );

    const rows = [];
    for (const sector of sectors) {
        rows.push({
            label: sector.name,
            value: sector.passages,
            valueText: `${formatNumber(sector.passages)} (${percent(sector.passages, total)} %)`,
            color: sectorColor(sector.name),
            tooltip: `${sector.name} : ${sector.documents} documents, ${formatNumber(sector.words)} mots, ${formatNumber(sector.passages)} passages`,
        });
    }
    horizontalBarChart(body, rows);
}

/* 4. Distribution de la taille des passages. */
function renderPassageSizes(indicators) {
    const sizes = indicators.passage_sizes;

    const body = addSection(
        "4. Taille des passages (en caractères)",
        `Médiane ${sizes.median}, moyenne ${sizes.mean}, minimum ${sizes.min}, maximum ${sizes.max}. Taille visée ${sizes.chunk_size}. ${sizes.short_count} passages de moins de ${sizes.short_threshold} caractères.`,
    );

    histogram(body, sizes.bins, sizes.chunk_size, `taille visée : ${sizes.chunk_size}`);
}

/* 5. Mots-clés de la thématique, par document. */
function renderKeywords(indicators) {
    const keywords = indicators.keywords;

    const body = addSection(
        "5. Mots-clés de la thématique",
        "Occurrences pour 1 000 mots (nombre brut au survol d'une case).",
    );

    const rows = [];
    for (const entry of keywords.documents) {
        const values = [];
        const tooltips = [];
        for (const keyword of keywords.keywords) {
            values.push(entry.per_1000_words[keyword]);
            tooltips.push(`${keyword} : ${entry.counts[keyword]} occurrences dans ${entry.source}`);
        }
        rows.push({
            label: entry.title,
            sector: entry.sector,
            values: values,
            tooltips: tooltips,
            onClick: () => filterOnDocument(entry.source),
        });
    }

    // Au-delà de 10 occurrences pour 1 000 mots (1 % des mots), la case est au plus foncé
    heatmapTable(body, keywords.keywords, rows, 10);
}

/* 6. Mots les plus fréquents du corpus. */
function renderTopWords(indicators) {
    const words = indicators.top_words;

    const body = addSection(
        "6. Mots les plus fréquents",
        `Les ${words.length} mots les plus fréquents du corpus, mots vides retirés.`,
    );

    const rows = [];
    for (const word of words) {
        rows.push({
            label: word.word,
            value: word.count,
            valueText: formatNumber(word.count),
            color: "#000080",
            tooltip: `${word.word} : ${formatNumber(word.count)} occurrences`,
        });
    }
    horizontalBarChart(body, rows);
}

/* 7. Projection des vecteurs des passages. */
function renderProjection(indicators) {
    const projection = indicators.projection;
    const first = formatDecimal(projection.explained_variance[0] * 100);
    const second = formatDecimal(projection.explained_variance[1] * 100);

    const body = addSection(
        "7. Carte des passages",
        `ACP des ${formatNumber(indicators.summary.passages)} vecteurs (384 dimensions). Variance conservée : ${first} % + ${second} %.`,
    );

    const points = [];
    for (const point of projection.points) {
        let location = point.source;
        if (point.page !== null) {
            location += `, page ${point.page}`;
        }
        points.push({
            x: point.x,
            y: point.y,
            sector: point.sector,
            tooltip: `${location} (${point.sector})\n${point.excerpt}`,
            onClick: () => filterOnDocument(point.source),
        });
    }
    scatterPlot(body, points, `Composante 1 (${first} %)`, `Composante 2 (${second} %)`);
}


// ---------------------------------------------------------------------------
// Chargement
// ---------------------------------------------------------------------------

async function loadAnalysis() {
    analysisLoaded = true;
    statusBar.textContent = "Calcul des indicateurs...";

    try {
        const indicators = await apiRequest("GET", "/analytics");
        analysisBox.innerHTML = "";

        // Résumé en tête de page
        const summary = indicators.summary;
        const intro = document.createElement("p");
        intro.textContent = `${summary.documents} documents, ${formatNumber(summary.words)} mots, ${formatNumber(summary.passages)} passages. Modèle d'embedding : ${summary.embedding_model}.`
            + " Survoler un élément pour le détail, cliquer sur un document pour l'utiliser comme filtre dans la conversation.";
        analysisBox.appendChild(intro);

        renderFormats(indicators);
        renderDocuments(indicators);
        renderSectors(indicators);
        renderPassageSizes(indicators);
        renderKeywords(indicators);
        renderTopWords(indicators);
        renderProjection(indicators);

        statusBar.textContent = "Prêt";
    } catch (error) {
        // Données absentes (409) ou API arrêtée. On pourra réessayer en rouvrant l'onglet.
        analysisBox.innerHTML = "";
        const message = document.createElement("p");
        message.className = "error";
        message.textContent = error.message;
        analysisBox.appendChild(message);
        statusBar.textContent = "Erreur";
        analysisLoaded = false;
    }
}


// ---------------------------------------------------------------------------
// Démarrage
// ---------------------------------------------------------------------------

for (const tab of document.querySelectorAll(".tab")) {
    tab.addEventListener("click", () => showView(tab.dataset.view));
}
