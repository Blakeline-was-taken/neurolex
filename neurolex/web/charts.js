/*
    Graphiques de l'onglet Analyse (étape 7).

    Chaque graphique est un dessin SVG construit élément par élément (le tableau des mots-clés est un simple tableau HTML).
    Les infobulles au survol utilisent l'élément <title> du SVG, que le navigateur affiche tout seul.
*/


// Couleur de chaque filière, prise dans la palette de 16 couleurs de Windows 95
const SECTOR_COLORS = {
    politique: "#808080",
    eolien: "#0000ff",
    solaire: "#c0a000",
    hydraulique: "#008080",
    chaleur: "#ff0000",
    electricite: "#800080",
    geothermie: "#804000",
    bioenergies: "#008000",
    transverse: "#000000",
};

// Couleurs utilisées quand il n'y a pas de filière (formats par exemple)
const PALETTE = ["#000080", "#008080", "#c0a000", "#800000", "#008000", "#800080", "#808080", "#000000"];

const SVG_NAMESPACE = "http://www.w3.org/2000/svg";


// ---------------------------------------------------------------------------
// Outils
// ---------------------------------------------------------------------------

/* Crée un élément SVG avec ses attributs. */
function svgElement(tag, attributes) {
    const element = document.createElementNS(SVG_NAMESPACE, tag);
    for (const [name, value] of Object.entries(attributes)) {
        element.setAttribute(name, value);
    }
    return element;
}

/* Ajoute une infobulle à un élément SVG. */
function addTooltip(element, text) {
    const title = svgElement("title", {});
    title.textContent = text;
    element.appendChild(title);
}

/* Crée un texte SVG. */
function svgText(x, y, text, attributes) {
    const element = svgElement("text", { x: x, y: y, ...attributes });
    element.textContent = text;
    return element;
}

/* Raccourcit un libellé trop long pour la place disponible. */
function shorten(text, maxLength) {
    if (text.length <= maxLength) {
        return text;
    }
    return text.slice(0, maxLength - 3) + "...";
}

/* Formate un nombre (espace entre les milliers). */
function formatNumber(value) {
    return value.toLocaleString("fr-FR");
}

/* Formate un nombre avec une décimale (virgule décimale). */
function formatDecimal(value) {
    return value.toLocaleString("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
}

/* Part en pourcentage, avec une décimale ("36,9"). */
function formatShare(part, total) {
    return formatDecimal((part / total) * 100);
}

/* Couleur d'une filière (gris foncé si elle est inconnue). */
function sectorColor(sector) {
    return SECTOR_COLORS[sector] || "#404040";
}


// ---------------------------------------------------------------------------
// Barres horizontales
// ---------------------------------------------------------------------------

/*
    Graphique en barres horizontales, une barre par ligne.
*/
function horizontalBarChart(container, rows) {
    const width = 700;
    const labelWidth = 270;    // place réservée aux libellés, à gauche
    const valueWidth = 90;     // place réservée aux valeurs, à droite des barres
    const rowHeight = 18;
    const height = rows.length * rowHeight + 4;

    const svg = svgElement("svg", { viewBox: `0 0 ${width} ${height}`, width: width, class: "chart" });

    // La plus grande valeur occupe toute la largeur disponible
    let maxValue = 0;
    for (const row of rows) {
        maxValue = Math.max(maxValue, row.value);
    }
    const barArea = width - labelWidth - valueWidth;

    rows.forEach((row, i) => {
        const y = i * rowHeight + 2;
        const barWidth = Math.max(1, (row.value / maxValue) * barArea);

        // Groupe libellé + barre + valeur, pour que l'infobulle et le clic portent sur toute la ligne
        const group = svgElement("g", {});
        if (row.onClick) {
            group.setAttribute("class", "clickable");
            group.addEventListener("click", row.onClick);
        }

        group.appendChild(svgText(labelWidth - 6, y + 12, shorten(row.label, 42), { "text-anchor": "end" }));
        group.appendChild(svgElement("rect", {
            x: labelWidth, y: y + 2, width: barWidth, height: rowHeight - 5, fill: row.color,
        }));
        group.appendChild(svgText(labelWidth + barWidth + 4, y + 12, row.valueText));

        addTooltip(group, row.tooltip);
        svg.appendChild(group);
    });

    container.appendChild(svg);
}


// ---------------------------------------------------------------------------
// Camembert
// ---------------------------------------------------------------------------

/*
    Camembert avec sa légende. `title` s'affiche au-dessus.
*/
function pieChart(container, slices, title) {
    const size = 200;
    const radius = 80;
    const center = size / 2;

    const box = document.createElement("div");
    box.className = "pie";

    const heading = document.createElement("div");
    heading.className = "chart-title";
    heading.textContent = title;
    box.appendChild(heading);

    const svg = svgElement("svg", { viewBox: `0 0 ${size} ${size}`, width: size, height: size, class: "chart" });

    let total = 0;
    for (const slice of slices) {
        total += slice.value;
    }

    // Chaque part est un arc de cercle. Les angles partent du haut (-90°) et tournent dans le sens des aiguilles d'une montre.
    let angle = -Math.PI / 2;
    for (const slice of slices) {
        const sweep = (slice.value / total) * 2 * Math.PI;
        const tooltip = `${slice.label} : ${formatNumber(slice.value)} (${formatShare(slice.value, total)} %)`;

        // Une part qui fait tout le cercle ne peut pas être dessinée comme un arc
        let shape;
        if (sweep >= 2 * Math.PI - 0.0001) {
            shape = svgElement("circle", { cx: center, cy: center, r: radius, fill: slice.color });
        } else {
            const x1 = center + radius * Math.cos(angle);
            const y1 = center + radius * Math.sin(angle);
            const x2 = center + radius * Math.cos(angle + sweep);
            const y2 = center + radius * Math.sin(angle + sweep);
            // large-arc vaut 1 si la part dépasse un demi-cercle
            const largeArc = sweep > Math.PI ? 1 : 0;
            const path = `M ${center} ${center} L ${x1} ${y1} A ${radius} ${radius} 0 ${largeArc} 1 ${x2} ${y2} Z`;
            shape = svgElement("path", { d: path, fill: slice.color, stroke: "#ffffff", "stroke-width": 1 });
        }
        addTooltip(shape, tooltip);
        svg.appendChild(shape);

        angle += sweep;
    }
    box.appendChild(svg);

    // Légende
    const legend = document.createElement("div");
    legend.className = "legend";
    for (const slice of slices) {
        const item = document.createElement("div");
        const swatch = document.createElement("span");
        swatch.className = "swatch";
        swatch.style.background = slice.color;
        item.appendChild(swatch);
        item.appendChild(document.createTextNode(`${slice.label} : ${formatNumber(slice.value)} (${formatShare(slice.value, total)} %)`));
        legend.appendChild(item);
    }
    box.appendChild(legend);

    container.appendChild(box);
}


// ---------------------------------------------------------------------------
// Histogramme
// ---------------------------------------------------------------------------

/*
    Histogramme vertical.
*/
function histogram(container, bins, markerValue, markerLabel) {
    const width = 700;
    const height = 260;
    const margin = { left: 50, right: 10, top: 20, bottom: 35 };
    const plotWidth = width - margin.left - margin.right;
    const plotHeight = height - margin.top - margin.bottom;

    const svg = svgElement("svg", { viewBox: `0 0 ${width} ${height}`, width: width, class: "chart" });

    const minX = bins[0].start;
    const maxX = bins[bins.length - 1].end;
    let maxCount = 0;
    for (const bin of bins) {
        maxCount = Math.max(maxCount, bin.count);
    }

    // Conversion d'une valeur (caractères, nombre de passages) en position dans le dessin
    const toX = (value) => margin.left + ((value - minX) / (maxX - minX)) * plotWidth;
    const toY = (count) => margin.top + plotHeight - (count / maxCount) * plotHeight;

    // Axes
    svg.appendChild(svgElement("line", {
        x1: margin.left, y1: margin.top + plotHeight, x2: width - margin.right, y2: margin.top + plotHeight, stroke: "#000000",
    }));
    svg.appendChild(svgElement("line", {
        x1: margin.left, y1: margin.top, x2: margin.left, y2: margin.top + plotHeight, stroke: "#000000",
    }));

    // Graduations de l'axe horizontal
    for (let value = minX; value <= maxX; value += 100) {
        svg.appendChild(svgText(toX(value), height - 18, value, { "text-anchor": "middle" }));
    }
    svg.appendChild(svgText(margin.left + plotWidth / 2, height - 3, "Taille du passage (caractères)", { "text-anchor": "middle" }));

    // Graduations de l'axe vertical
    for (const count of [0, Math.round(maxCount / 2), maxCount]) {
        svg.appendChild(svgText(margin.left - 6, toY(count) + 4, count, { "text-anchor": "end" }));
    }

    // Barres
    for (const bin of bins) {
        const bar = svgElement("rect", {
            x: toX(bin.start) + 1,
            y: toY(bin.count),
            width: Math.max(1, toX(bin.end) - toX(bin.start) - 2),
            height: margin.top + plotHeight - toY(bin.count),
            fill: "#000080",
        });
        addTooltip(bar, `${bin.start} à ${bin.end} caractères : ${formatNumber(bin.count)} passages`);
        svg.appendChild(bar);
    }

    // Repère vertical (taille cible des passages)
    svg.appendChild(svgElement("line", {
        x1: toX(markerValue), y1: margin.top - 5, x2: toX(markerValue), y2: margin.top + plotHeight,
        stroke: "#ff0000", "stroke-dasharray": "4 3",
    }));
    svg.appendChild(svgText(toX(markerValue) + 4, margin.top + 5, markerLabel, { fill: "#ff0000" }));

    container.appendChild(svg);
}


// ---------------------------------------------------------------------------
// Tableau de chaleur (mots-clés par document)
// ---------------------------------------------------------------------------

/*
    Tableau dont chaque case est plus ou moins foncée selon sa valeur.
    `columns` : les en-têtes de colonnes.
    `saturation` : valeur à partir de laquelle la case est la plus foncée.
*/
function heatmapTable(container, columns, rows, saturation) {
    const table = document.createElement("table");
    table.className = "heatmap";

    // En-tête
    const header = document.createElement("tr");
    for (const text of ["Filière", "Document", ...columns]) {
        const cell = document.createElement("th");
        cell.textContent = text;
        header.appendChild(cell);
    }
    table.appendChild(header);

    for (const row of rows) {
        const line = document.createElement("tr");

        // Filière, avec sa couleur
        const sectorCell = document.createElement("td");
        const swatch = document.createElement("span");
        swatch.className = "swatch";
        swatch.style.background = sectorColor(row.sector);
        sectorCell.appendChild(swatch);
        sectorCell.appendChild(document.createTextNode(row.sector));
        line.appendChild(sectorCell);

        // Document, cliquable
        const labelCell = document.createElement("td");
        labelCell.textContent = shorten(row.label, 45);
        labelCell.title = row.label;
        if (row.onClick) {
            labelCell.className = "clickable";
            labelCell.addEventListener("click", row.onClick);
        }
        line.appendChild(labelCell);

        // Une case par mot-clé. L'intensité va de 0 (blanc) à 1 (bleu marine), plafonnée à `saturation`.
        row.values.forEach((value, i) => {
            const cell = document.createElement("td");
            cell.className = "value";
            const intensity = Math.min(1, value / saturation);
            cell.style.background = `rgba(0, 0, 128, ${intensity})`;
            if (intensity > 0.5) {
                cell.style.color = "#ffffff";    // texte blanc sur fond foncé
            }
            if (value > 0) {
                cell.textContent = formatDecimal(value);
            }
            cell.title = row.tooltips[i];
            line.appendChild(cell);
        });

        table.appendChild(line);
    }

    container.appendChild(table);
}


// ---------------------------------------------------------------------------
// Nuage de points (projection des passages)
// ---------------------------------------------------------------------------

/*
    Nuage de points coloré par filière, avec une légende cliquable qui masque ou affiche une filière.
*/
function scatterPlot(container, points, xLabel, yLabel) {
    const width = 700;
    const height = 480;
    const margin = 30;

    // Bornes des données, pour que le nuage remplisse le dessin
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const point of points) {
        minX = Math.min(minX, point.x);
        maxX = Math.max(maxX, point.x);
        minY = Math.min(minY, point.y);
        maxY = Math.max(maxY, point.y);
    }
    const toX = (x) => margin + ((x - minX) / (maxX - minX)) * (width - 2 * margin);
    const toY = (y) => height - margin - ((y - minY) / (maxY - minY)) * (height - 2 * margin);    // y vers le haut

    const svg = svgElement("svg", { viewBox: `0 0 ${width} ${height}`, width: width, class: "chart scatter" });
    svg.appendChild(svgElement("rect", { x: 0, y: 0, width: width, height: height, fill: "#ffffff", stroke: "#808080" }));
    svg.appendChild(svgText(width / 2, height - 8, xLabel, { "text-anchor": "middle" }));
    svg.appendChild(svgText(12, height / 2, yLabel, { "text-anchor": "middle", transform: `rotate(-90 12 ${height / 2})` }));

    // Un groupe par filière, pour pouvoir masquer une filière d'un coup
    const groups = {};
    for (const point of points) {
        if (!groups[point.sector]) {
            groups[point.sector] = svgElement("g", {});
            svg.appendChild(groups[point.sector]);
        }

        const circle = svgElement("circle", {
            cx: toX(point.x), cy: toY(point.y), r: 2.5, fill: sectorColor(point.sector), "fill-opacity": 0.6,
        });
        addTooltip(circle, point.tooltip);
        if (point.onClick) {
            circle.setAttribute("class", "clickable");
            circle.addEventListener("click", point.onClick);
        }
        groups[point.sector].appendChild(circle);
    }
    container.appendChild(svg);

    // Légende
    const legend = document.createElement("div");
    legend.className = "legend scatter-legend";
    for (const sector of Object.keys(groups).sort()) {
        const item = document.createElement("label");
        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.checked = true;
        checkbox.addEventListener("change", () => {
            groups[sector].style.display = checkbox.checked ? "" : "none";
        });
        const swatch = document.createElement("span");
        swatch.className = "swatch";
        swatch.style.background = sectorColor(sector);

        item.appendChild(checkbox);
        item.appendChild(swatch);
        item.appendChild(document.createTextNode(sector));
        legend.appendChild(item);
    }
    container.appendChild(legend);
}
