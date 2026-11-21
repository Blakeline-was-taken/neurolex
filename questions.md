# Questions de validation

Dix questions dont la réponse se trouve explicitement dans un document du corpus. Elles serviront à choisir les réglages de découpage (étape 3) et du RAG (étape 5), puis à mesurer la qualité finale (étape 8).

Règles suivies pour écrire les questions :
- Une seule réponse factuelle, vérifiable
- Formulée comme un utilisateur la poserait, sans reprendre mot pour mot le texte source pour tester la recherche par le sens et pas seulement par mots-clés
- Réparties sur les quatre formats et sur plusieurs filières

### Q1. Quelle part de la consommation d'énergie primaire de la France les énergies renouvelables représentaient-elles en 2024 ?

- **Réponse attendue :** 15,8% (407 TWh), selon les données provisoires de l'édition 2025 des Chiffres clés
- **Source :** `sdes_enr_2025_resultats.html`
- **Remarque :** les données définitives (`sdes_enr_2024_donnees_definitives.html`) donnent 16 % (415 TWh sur 2 577 TWh). Comme pour Q3, deux chiffres justes coexistent : le RAG doit dire d'où vient le sien.

### Q2. Combien d'énergie primaire renouvelable la France a-t-elle produite en 2024, et comment a-t-elle évolué par rapport à 2023 ?

- **Réponse attendue :** 388 TWh, en hausse de 4 % par rapport à 2023
- **Source :** `sdes_enr_2024_donnees_definitives.html`

### Q3. Quelle était la puissance du parc éolien français à la fin de 2024, sur terre et en mer ?

- **Réponse attendue :** 23,5 GW d'éolien terrestre et 1,5 GW d'éolien en mer
- **Source :** `sdes_tableau_de_bord_eolien_t4_2024.html`
- **Remarque :** J'aime particulièrement cette question, parce qu'elle a deux réponses possibles, RTE donne 22,9 GW pour l'éolien terrestre. Les deux chiffres sont justes, mais ne couvrent pas le même périmètre. Cette question va forcer le RAG à citer sa source.

### Q4. En 2024, quelle filière a dépassé l'éolien terrestre en puissance installée selon RTE, et de combien a-t-elle progressé dans l'année ?

- **Réponse attendue :** le solaire photovoltaïque, avec 24,3 GW contre 22,9 GW pour l'éolien terrestre, après une hausse record de 5 GW en 2024
- **Source :** `rte_bilan_electrique_2024_parc_production.pdf`

### Q5. Quelle part de la consommation d'électricité de la France métropolitaine la production renouvelable a-t-elle couverte en 2024 ?

- **Réponse attendue :** 33,9%
- **Source :** `panorama_electricite_renouvelable_2024.pdf`

### Q6. Quel niveau de consommation d'énergie finale le projet de PPE 3 vise-t-il pour 2030 ?

- **Réponse attendue :** 1 243 TWh, soit une baisse d'environ 29% par rapport à 2012
- **Source :** `ppe3_projet_consultation_2025.pdf`
- **Remarque :** il s'agit du projet soumis à consultation en mars 2025, pas du texte final adopté par décret le 12 février 2026.

### Q7. Quels objectifs la PPE fixe-t-elle pour le biométhane injecté dans les réseaux de gaz ?

- **Réponse attendue :** 44 TWh en 2030, et entre 47 et 82 TWh en 2035
- **Source :** `ecologie_biogaz.html`

### Q8. Jusqu'à quelle puissance une installation photovoltaïque sur bâtiment peut-elle encore bénéficier de l'obligation d'achat après la réforme des seuils ?

- **Réponse attendue :** moins de 100 kWc, les installations de 100 à 500 kWc passent par un appel d'offres
- **Source :** `rapport_presentation_decret_seuils_oa.docx`

### Q9. Quelle est la puissance installée de l'usine marémotrice de la Rance ?

- **Réponse attendue :** 240 MW
- **Source :** `wikipedia_usine_maremotrice_rance.txt`

### Q10. Combien d'éoliennes compte le parc en mer de Saint-Nazaire, et quelle est sa puissance ?

- **Réponse attendue :** 80 éoliennes, pour 480 MW
- **Source :** `wikipedia_parc_eolien_mer_saint_nazaire.txt`

### Q0. (question de contrôle hors corpus) Quel est le prix du kWh d'électricité nucléaire fixé pour 2027 ?

- **Réponse attendue :** le système doit répondre qu'il ne sait pas d'après les documents.
