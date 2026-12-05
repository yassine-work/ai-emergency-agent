// Builds docs/presentation/soutenance.pptx (French slides for the defense).
// Usage:  npm install pptxgenjs@3  &&  node docs/presentation/build_slides.js
// All numbers come from results/ (seed 42); keep them in sync with the report.
const path = require("path");
const pptxgen = require("pptxgenjs");

const OUT = path.join(__dirname, "soutenance.pptx");
// Member names: edit docs/team_names.json (or run scripts/set_team_names.py), then rebuild.
const NAMES = require(path.join(__dirname, "..", "team_names.json"));
const MEMBERS = ["E1", "E2", "E3", "E4"].map((k) => (NAMES[k] && NAMES[k] !== k ? `${k} ${NAMES[k]}` : k)).join(" · ");
const P = {
  navy: "14213D", ink: "1B1F2A", red: "C1272D", teal: "0F7C80", amber: "D98E04",
  slate: "5B6C8F", mist: "EEF2F6", line: "C9D2DE", grey: "6B7280", white: "FFFFFF",
  green: "2E7D4F",
};
const HEAD = "Cambria", BODY = "Calibri";
const DISCLAIMER = "Simulation pédagogique d'aide à la décision : aucun diagnostic ni traitement médical réel. Données simulées.";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.title = "Agent intelligent intégré pour la gestion des urgences";
pres.subject = "GL4 IA - soutenance";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };

// ------------------------------------------------------------------ layouts
pres.defineSlideMaster({
  title: "TITRE",
  background: { color: P.navy },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 1.6, fontFace: HEAD,
      fontSize: 40, bold: true, color: P.white, valign: "bottom", align: "left" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.75, w: 11.7, h: 1.2, fontFace: BODY,
      fontSize: 20, color: "CADCFC", valign: "top", align: "left" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENU",
  background: { color: P.white },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.3, w: 9.5, h: 0.85, fontFace: HEAD,
      fontSize: 28, bold: true, color: P.navy, valign: "middle", align: "left" }, text: "" } },
    { text: { text: DISCLAIMER, options: { x: 0.6, y: 7.02, w: 10.5, h: 0.3, fontFace: BODY, fontSize: 10,
      color: P.grey } } },
  ],
  slideNumber: { x: 12.25, y: 7.02, w: 0.5, h: 0.3, fontFace: BODY, fontSize: 10, color: P.grey },
});

// ------------------------------------------------------------------ helpers
let n = 0;
// "Yassine TRABELSI" -> "Y. TRABELSI"
const short = (full) => { const p = full.trim().split(/\s+/); return p.length > 1 ? `${p[0][0]}. ${p.slice(1).join(" ")}` : full; };
const id = (s) => `${s}-${++n}`;
function content(title, section, member) {
  const s = pres.addSlide({ masterName: "CONTENU", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  if (member) {
    const label = NAMES[member] && NAMES[member] !== member ? `${member} · ${short(NAMES[member])}` : member;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 10.35, y: 0.5, w: 2.4, h: 0.45, rectRadius: 0.22,
      fill: { color: P.navy }, line: { color: P.navy }, objectName: id("chip") });
    s.addText(label, { x: 10.35, y: 0.5, w: 2.4, h: 0.45, fontSize: 13, bold: true, color: P.white,
      align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: id("chip-text") });
  }
  return s;
}
function card(s, x, y, w, h, title, body, accent = P.navy, opts = {}) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: opts.fill || P.mist },
    line: { color: opts.fill || P.mist }, objectName: id("card") });
  s.addText(title, { x: x + 0.2, y: y + 0.12, w: w - 0.4, h: 0.45, fontSize: opts.titleSize || 18, bold: true,
    color: accent, margin: 0, valign: "middle", isTextBox: true, objectName: id("card-title") });
  if (body) {
    const runs = Array.isArray(body)
      ? body.map((t, i) => (typeof t === "object" ? t : { text: t, options: { bullet: true, breakLine: i < body.length - 1, paraSpaceAfter: 4 } }))
      : body;
    s.addText(runs, { x: x + 0.2, y: y + 0.62, w: w - 0.4, h: h - 0.75, fontSize: opts.size || 15, color: P.ink,
      margin: 0, valign: "top", isTextBox: true, objectName: id("card-body") });
  }
}
function stat(s, x, y, w, value, label, color = P.red) {
  s.addText(value, { x, y, w, h: 0.9, fontFace: HEAD, fontSize: 44, bold: true, color, margin: 0,
    isTextBox: true, objectName: id("stat") });
  s.addText(label, { x, y: y + 0.9, w, h: 0.6, fontSize: 14, color: P.grey, margin: 0, valign: "top",
    isTextBox: true, objectName: id("stat-label") });
}
function code(s, x, y, w, h, lines, size = 12) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.06, fill: { color: "1E2433" },
    line: { color: "1E2433" }, objectName: id("code-bg") });
  s.addText(lines.join("\n"), { x: x + 0.2, y: y + 0.12, w: w - 0.4, h: h - 0.24, fontFace: "Courier New",
    fontSize: size, color: "E6EDF3", margin: 0, valign: "top", isTextBox: true, objectName: id("code") });
}
function box(s, x, y, w, h, title, sub, fill, color = P.ink) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill },
    line: { color: P.line, width: 1 }, objectName: id("node") });
  s.addText([{ text: title, options: { bold: true, breakLine: true, fontSize: 15 } },
    { text: sub, options: { fontSize: 12, color: P.slate } }],
    { x: x + 0.08, y, w: w - 0.16, h, align: "center", valign: "middle", color, margin: 0, isTextBox: true,
      objectName: id("node-text") });
}
function arrow(s, x1, y1, x2, y2, opts = {}) {
  const x = Math.min(x1, x2), y = Math.min(y1, y2);
  s.addShape(pres.shapes.LINE, { x, y, w: Math.abs(x2 - x1) || 0.001, h: Math.abs(y2 - y1) || 0.001,
    flipH: x2 < x1, flipV: y2 < y1,
    line: { color: opts.color || P.slate, width: 1.75, endArrowType: "triangle", dashType: opts.dash || "solid" },
    objectName: id("arrow") });
  if (opts.label) {
    s.addText(opts.label, { x: (x1 + x2) / 2 - 0.8, y: (y1 + y2) / 2 - 0.32, w: 1.6, h: 0.28, fontSize: 11,
      italic: true, color: P.slate, align: "center", margin: 0, isTextBox: true, objectName: id("arrow-label") });
  }
}
const axis = { catAxisLabelColor: P.grey, valAxisLabelColor: P.grey, catAxisLabelFontFace: "+mn-lt",
  valAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
  valGridLine: { color: "E5E7EB", size: 0.75 }, catGridLine: { style: "none" }, dataLabelFontFace: "+mn-lt",
  dataLabelFontSize: 12, dataLabelColor: P.ink, titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: P.ink };

// ================================================================== slides
// 1 - title
pres.addSection({ title: "Introduction" });
let s = pres.addSlide({ masterName: "TITRE", sectionTitle: "Introduction" });
s.addText("Agent intelligent intégré pour la gestion des urgences", { placeholder: "title" });
s.addText("GL4 – Intelligence artificielle · Soutenance · Décembre 2026\n" + MEMBERS, { placeholder: "body" });
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.8, y: 5.6, w: 11.7, h: 0.9, rectRadius: 0.1, fill: { color: "22325A" },
  line: { color: P.red, width: 1.5 }, objectName: "disclaimer-box" });
s.addText("⚠  " + DISCLAIMER, { x: 1.0, y: 5.6, w: 11.3, h: 0.9, fontSize: 16, color: P.white, valign: "middle",
  margin: 0, isTextBox: true, objectName: "disclaimer" });
s.addNotes("E1 présente l'équipe et le plan. Insister sur l'avertissement : prototype pédagogique, données simulées.");

// 2 - problem
s = content("Une seule question : faire coopérer les techniques d'IA", "Introduction");
s.addText("« Comment différentes techniques d'IA peuvent-elles coopérer au sein d'un seul agent pour décider dans un environnement d'urgence complexe et dynamique ? »",
  { x: 0.6, y: 1.35, w: 12.1, h: 0.9, fontFace: HEAD, fontSize: 20, italic: true, color: P.navy, margin: 0,
    isTextBox: true, objectName: "question" });
card(s, 0.6, 2.55, 3.85, 3.0, "Contraintes", ["Ressources rares : 1 lit USI, 2 médecins", "Patients qui se dégradent",
  "Pannes et arrivées imprévues", "Décisions justifiables"], P.red, { size: 18 });
card(s, 4.75, 2.55, 3.85, 3.0, "Nos règles", ["Aucun LLM, Python uniquement", "Logique, recherche et planification écrites par nous",
  "Résultats réels uniquement (graine 42)", "111 tests pytest"], P.teal, { size: 18 });
card(s, 8.9, 2.55, 3.85, 3.0, "Livré", ["Agent de bout en bout", "Interface Streamlit + CLI + JSON",
  "3 scénarios dont 2 dynamiques", "Rapport LaTeX de 32 pages"], P.navy, { size: 18 });
s.addNotes("E1 – 1 min. Lire la question de l'énoncé, puis les contraintes. Annoncer : chaque technique a un rôle, aucune ne décide seule.");

// 3 - architecture
s = content("Architecture : chaque technique a un rôle", "Introduction");
box(s, 0.6, 1.5, 2.6, 1.0, "Bloc 1 Environnement", "état, événements", "F3F4F6");
box(s, 4.1, 1.5, 2.6, 1.0, "Faits de perception", "state_to_facts", "E8EEFB");
box(s, 0.6, 3.0, 2.6, 1.0, "Bloc 3 ML", "instantané → ML_Risk", "E6F4EA");
box(s, 0.6, 4.4, 2.6, 1.0, "Bloc 3 DL (GRU)", "séquence → DL_Risk", "E6F4EA");
box(s, 4.1, 3.0, 2.6, 2.4, "Bloc 2 KB", "34 règles de Horn\nchaînage avant\nrésolution tracée\n→ besoins", "FDF0E1");
box(s, 7.6, 3.0, 2.6, 1.0, "Bloc 4 Recherche", "UCS / A* → allocation", "FBE7E8");
box(s, 7.6, 1.5, 2.6, 1.0, "Bloc 5 Planification", "STRIPS + A* + validateur", "F1E8F5");
box(s, 7.6, 4.4, 2.6, 1.0, "Bloc 6 Orchestrateur", "surveille, replanifie", "FFF6D6");
arrow(s, 3.2, 2.0, 4.1, 2.0, { label: "conversion" });
arrow(s, 5.4, 2.5, 5.4, 3.0);
arrow(s, 3.2, 3.5, 4.1, 3.5, { label: "preuve" });
arrow(s, 3.2, 4.9, 4.1, 4.9, { label: "preuve" });
arrow(s, 6.7, 3.5, 7.6, 3.5, { label: "besoins" });
arrow(s, 8.9, 3.0, 8.9, 2.5);
arrow(s, 8.9, 4.4, 8.9, 4.0, { dash: "dash" });
card(s, 10.55, 1.5, 2.2, 3.9, "Lecture", [
  "Le ML et le DL estiment",
  "La KB interprète",
  "La recherche choisit",
  "La planification ordonne",
  "L'agent surveille"], P.navy, { size: 16, titleSize: 17 });
s.addText("Les blocs ne s'appellent jamais directement : ils échangent des contrats pydantic (Prediction → Requirement → Allocation → Plan).",
  { x: 0.6, y: 5.85, w: 12.1, h: 0.6, fontSize: 15, color: P.slate, margin: 0, isTextBox: true, objectName: "archi-note" });
s.addNotes("E1 – 1 min 30. Suivre le flux : l'environnement donne des faits ; le ML et le DL produisent des preuves ; la KB déduit des besoins ; la recherche alloue ; la planification ordonne ; l'orchestrateur relance si besoin.");

// 4 - deliberation cycle
pres.addSection({ title: "Bloc 1 et 6" });
s = content("Cycle de délibération : ne replanifier que si nécessaire", "Bloc 1 et 6", "E1");
const steps = [["1", "Percevoir", "apply_event (pur) → ChangeSet"], ["2", "Re-prédire", "seulement les patients touchés"],
  ["3", "Raisonner", "faits régénérés, clôture recalculée"], ["4", "Décider", "besoins changés ? ressource ? plan invalide ?"],
  ["5", "Chercher + planifier", "sur l'état courant (continuité)"], ["6", "Exécuter", "préconditions vérifiées avant chaque action"]];
steps.forEach(([k, t, d], i) => {
  const x = 0.6 + i * 2.05;
  s.addShape(pres.shapes.OVAL, { x: x + 0.6, y: 1.6, w: 0.7, h: 0.7, fill: { color: i === 3 ? P.red : P.navy },
    line: { color: P.white }, objectName: id("step-dot") });
  s.addText(k, { x: x + 0.6, y: 1.6, w: 0.7, h: 0.7, fontSize: 20, bold: true, color: P.white, align: "center",
    valign: "middle", margin: 0, isTextBox: true, objectName: id("step-num") });
  s.addText(t, { x, y: 2.45, w: 1.9, h: 0.45, fontSize: 16, bold: true, color: P.navy, align: "center", margin: 0,
    isTextBox: true, objectName: id("step-title") });
  s.addText(d, { x, y: 2.9, w: 1.9, h: 1.0, fontSize: 13, color: P.ink, align: "center", valign: "top", margin: 0,
    isTextBox: true, objectName: id("step-desc") });
});
card(s, 0.6, 4.25, 6.0, 2.45, "Bloc 1 : représentation", ["HospitalState : patients, 6 types de ressources, affectations, soins réalisés",
  "Disponibilité dérivée (en service ∧ non affectée), jamais stockée", "Faits avec le vocabulaire de l'énoncé : Age(P1,72), Type(ICU1,ICU)…"], P.navy, { size: 16 });
card(s, 6.85, 4.25, 5.9, 2.45, "Objectifs → coût pondéré", ["Priorité lexicographique : 1 / 10 / 100 / 1000",
  "Besoin non servi : w × (10 + attente)", "USI dégradée : lit + moniteur w×5, lit seul w×8", "Continuité des soins : réaffecter coûte 4"], P.red, { size: 16 });
s.addNotes("E1 – 1 min 30. L'étape 4 est le cœur du Bloc 6 : trois motifs de replanification. Sinon, l'agent poursuit son plan (scénario 3 : 3 mesures sur 5 ne changent rien).");

// 5 - logic
pres.addSection({ title: "Bloc 2 - Logique" });
s = content("Bloc 2 : une KB qui déduit, et ne stocke pas les conclusions", "Bloc 2 - Logique", "E2");
card(s, 0.6, 1.4, 5.9, 2.55, "Écrit par nous", ["Unification de Robinson + test d'occurrence", "Chaînage avant semi-naïf avec dérivations",
  "Résolution : set-of-support, préférence unitaire, extraction de réponse", "Prédicats intégrés : Less, GreaterEq…"], P.navy, { size: 17 });
card(s, 0.6, 4.15, 5.9, 2.55, "34 règles, 5 familles", ["Abstraction : SpO2 < 92 → Hypoxemia", "Risque : ChestPain ∧ LowBP → HighRisk (énoncé)",
  "Apprentissage : DL_Risk(x,Critical,p) ∧ p ≥ 0,7 → CriticalRisk", "Besoins : CriticalRisk → RequiresICU (énoncé)"], P.teal, { size: 17 });
code(s, 6.8, 1.4, 5.95, 5.3, [
  "Chaînage avant (scénario 1)",
  "",
  "[R01] SystolicBP(P1,90) ∧ LessEq(90,90)",
  "      ⊢ LowBloodPressure(P1)  θ={v/90,x/P1}",
  "[L01] DL_Risk(P1,Critical,0.99)",
  "      ∧ GreaterEq(0.99,0.7)",
  "      ⊢ CriticalRisk(P1)      θ={p/0.99,x/P1}",
  "[R10] ChestPain(P1) ∧ LowBloodPressure(P1)",
  "      ⊢ HighRisk(P1)",
  "[R20] CriticalRisk(P1) ⊢ RequiresICU(P1)",
  "[R26] ChestPain(P1)",
  "      ∧ RequiresUrgentEvaluation(P1)",
  "      ⊢ RequiresSpecialist(P1,Cardiology)",
  "",
  "unify(RequiresSpecialist(x,Cardiology),",
  "      RequiresSpecialist(P1,Cardiology))",
  "  = {x/P1}"], 13);
s.addNotes("E2 – 1 min 30. Insister : les conclusions sont dérivées, un test refuse d'insérer un fait dérivé. Chaque fait dérivé garde sa règle et θ.");

// 6 - resolution
s = content("Résolution : RequiresICU(P1) ? prouvé en 3 étapes", "Bloc 2 - Logique", "E2");
code(s, 0.6, 1.4, 8.2, 5.3, [
  "C15 ¬RequiresICU(P1)                         [requête niée]",
  "",
  "1. C15 + C14 [¬CriticalRisk(x) ∨ RequiresICU(x)]",
  "   θ = {x/P1}   ⇒  C16 : ¬CriticalRisk(P1)",
  "",
  "2. C16 + C12 [CriticalRisk(x) ∨ ¬DL_Risk(x,Critical,p)",
  "              ∨ ¬GreaterEq(p,0.7)]",
  "   θ = {x/P1}   ⇒  C18 : ¬DL_Risk(P1,Critical,p)",
  "                        ∨ ¬GreaterEq(p,0.7)",
  "",
  "3. C18 + C1 [DL_Risk(P1,Critical,0.99)]",
  "   θ = {p/0.99}",
  "   GreaterEq(0.99,0.7) = vrai : littéral supprimé",
  "   ⇒  C21 : □",
  "",
  "La KB implique RequiresICU(P1)",
  "(4 clauses traitées, 6 résolvantes)"], 14);
card(s, 9.1, 1.4, 3.65, 5.3, "Pourquoi c'est solide", ["Correcte : chaque résolvante est conséquence de ses parents",
  "Complète pour des clauses de Horn avec la requête comme support", "Limite de 2000 étapes : « inconnu », jamais « faux »",
  "Test : la résolution prouve ce que le chaînage avant dérive"], P.teal, { size: 16 });
s.addNotes("E2 – 1 min 30. Lire la preuve pas à pas. Le prédicat intégré est évalué par attachement procédural. Requête avec variable : RequiresICU(x) renvoie {x/P1} grâce au littéral Answer.");

// 7 - data
pres.addSection({ title: "Bloc 3 - Apprentissage" });
s = content("Données simulées : rendre la complémentarité ML/DL mesurable", "Bloc 3 - Apprentissage", "E3");
stat(s, 0.6, 1.45, 2.9, "6 000", "patients simulés (graine 42)\n4 800 entraînement / 1 200 test", P.navy);
stat(s, 3.7, 1.45, 2.9, "6,5 %", "de patients Critical\n(déséquilibre volontaire)", P.red);
stat(s, 6.8, 1.45, 2.9, "0,636", "F1 max sans la tendance\n(oracle, variables cachées)", P.amber);
stat(s, 9.9, 1.45, 2.9, "0,889", "F1 max avec la tendance\n(oracle)", P.teal);
card(s, 0.6, 3.4, 6.0, 3.3, "Modèle latent", ["Condition cachée : décide quelles constantes dévient",
  "Sévérité s_t = s0 + drift·t : amélioration / stable / dégradation", "Étiquette = sévérité projetée : s_T + 3·max(drift,0) + 0,08·âgé",
  "Imperfections : 3 % de valeurs manquantes, 2 variables bruit, 4 % de bruit d'étiquette"], P.navy, { size: 16 });
card(s, 6.85, 3.4, 5.9, 3.3, "Limites assumées", ["Circularité : les modèles retrouvent les règles du générateur",
  "Avantage du DL en partie construit (l'étiquette dépend de la tendance)", "Seuils inspirés de NEWS2, non validés cliniquement",
  "Aucune conclusion médicale possible"], P.red, { size: 16 });
s.addNotes("E3 – 1 min 30. Pourquoi des données simulées : aucun jeu public n'a instantanés + séries + 4 classes pour les mêmes patients. L'oracle montre qu'un instantané plafonne à 0,64.");

// 8 - ML
s = content("ML : forêt aléatoire calibrée, proche du plafond", "Bloc 3 - Apprentissage", "E3");
s.addChart(pres.charts.BAR, [{ name: "F1 macro (test)", labels: ["Rég. log.", "Arbre", "Forêt", "k-NN", "SVM"],
  values: [0.466, 0.476, 0.544, 0.530, 0.510] }], {
  x: 0.6, y: 1.35, w: 6.6, h: 4.0, barDir: "col", chartColors: [P.slate, P.slate, P.red, P.slate, P.slate],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", valAxisMinVal: 0, valAxisMaxVal: 0.7,
  showTitle: true, title: "F1 macro sur le test (avant calibration), CV 5 plis pour le choix", showLegend: false, ...axis,
  objectName: "ml-chart" });
s.addText("Sélection par test de permutation (30 tirages) : arrival_hour et weight_kg écartés, comme attendu.",
  { x: 0.6, y: 5.55, w: 6.6, h: 0.9, fontSize: 14, color: P.slate, margin: 0, isTextBox: true, objectName: "ml-note" });
stat(s, 7.6, 1.45, 2.4, "0,560", "F1 macro calibré\n(plafond oracle 0,636)", P.navy);
stat(s, 10.3, 1.45, 2.4, "0,026", "ECE calibrée\n(0,080 avant)", P.teal);
card(s, 7.6, 3.45, 5.15, 3.25, "Ce que nous montrons honnêtement", ["Calibration : rappel Critical 0,359 → 0,308",
  "Sur les patients qui se dégradent : F1 0,344 seulement", "Erreurs presque toutes entre classes voisines",
  "Le ML est une preuve parmi d'autres, jamais le seul garde-fou"], P.red, { size: 16 });
s.addNotes("E3 – 1 min 30. Choix sur CV, pas sur le test. La calibration est nécessaire car la KB compare p à des seuils (L02 : p ≥ 0,7).");

// 9 - DL
s = content("DL : un GRU qui voit la tendance", "Bloc 3 - Apprentissage", "E3");
s.addChart(pres.charts.BAR, [
  { name: "F1 macro", labels: ["ML (forêt)", "Tendance (RL)", "GRU", "LSTM"], values: [0.560, 0.633, 0.763, 0.768] },
  { name: "F1 patients en dégradation", labels: ["ML (forêt)", "Tendance (RL)", "GRU", "LSTM"], values: [0.344, 0.590, 0.706, 0.688] },
], { x: 0.6, y: 1.35, w: 7.3, h: 4.6, barDir: "col", barGrouping: "clustered", chartColors: [P.navy, P.red],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", dataLabelFontSize: 10, valAxisMinVal: 0,
  valAxisMaxVal: 0.9, showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12,
  showTitle: true, title: "Même test de 1 200 patients", ...axis, objectName: "dl-chart" });
s.addText("RL = régression logistique sur pente et variation de chaque constante. Instantané seul (RL) : F1 0,473.", { x: 0.6, y: 6.05, w: 7.3, h: 0.4,
  fontSize: 12, color: P.grey, margin: 0, isTextBox: true, objectName: "dl-note" });
card(s, 8.2, 1.35, 4.55, 5.1, "Choix du modèle", ["GRU 32 unités, 5 028 paramètres, séquences empaquetées",
  "Troncature aléatoire de 3 à 8 mesures : prédit dès 4 mesures (F1 0,734)", "Entropie croisée pondérée, arrêt anticipé sur F1 de validation",
  "Temperature scaling : ECE 0,032 → 0,019", "Rappel Critical 0,872 contre 0,308 pour le ML", "Abstention s'il y a moins de 2 mesures"], P.navy, { size: 16 });
s.addNotes("E3 – 1 min 30. Le gain sur les patients en dégradation (0,344 → 0,706) est exactement la situation où une alerte précoce compte. La référence « tendance » montre ce qu'apporte une tendance calculée à la main.");

// 10 - GRU vs LSTM
s = content("GRU contre LSTM : 5 graines plutôt qu'une", "Bloc 3 - Apprentissage", "E3");
s.addChart(pres.charts.BAR, [
  { name: "GRU", labels: ["42", "1", "2", "3", "4"], values: [0.763, 0.766, 0.768, 0.765, 0.761] },
  { name: "LSTM", labels: ["42", "1", "2", "3", "4"], values: [0.768, 0.746, 0.742, 0.750, 0.769] },
], { x: 0.6, y: 1.35, w: 7.3, h: 5.1, barDir: "col", barGrouping: "clustered", chartColors: [P.navy, P.amber],
  valAxisMinVal: 0.70, valAxisMaxVal: 0.78, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000",
  dataLabelFontSize: 9, showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12,
  showTitle: true, title: "F1 macro par graine (axe tronqué à 0,70)", ...axis, objectName: "seed-chart" });
stat(s, 8.3, 1.45, 2.1, "0,765", "GRU\n± 0,003", P.navy);
stat(s, 10.6, 1.45, 2.1, "0,755", "LSTM\n± 0,012", P.amber);
card(s, 8.3, 3.5, 4.45, 2.95, "Conclusion prudente", ["Graine 42 seule : le LSTM semblait meilleur",
  "Sur 5 graines : GRU un peu meilleur et 4× plus stable", "20 % de paramètres en moins", "Écart faible : choix pour la stabilité"], P.navy, { size: 16 });
s.addNotes("E3 – 1 min. Question type : pourquoi pas un Transformer ? 8 pas de temps et 4 800 séquences : surdimensionné, risque de surapprentissage.");

// 11 - search
pres.addSection({ title: "Blocs 4 et 5" });
s = content("Recherche : allocation optimale avec UCS et A*", "Blocs 4 et 5", "E4");
card(s, 0.6, 1.35, 5.6, 2.9, "Formulation", ["État (k, U) : k patients décidés, U ressources engagées",
  "Action : une option par patient (ressource, substitut dégradé ou non servi)", "But : k = n, conflits impossibles par construction",
  "Brisure de symétrie entre ressources identiques"], P.navy, { size: 16 });
card(s, 0.6, 4.45, 5.6, 2.25, "Heuristique admissible et cohérente", [
  "h = Σ coût minimal de chaque patient restant, seul, sur les ressources libres", "Relaxation des conflits : jamais de surestimation"], P.teal, { size: 16 });
s.addChart(pres.charts.LINE, [
  { name: "UCS", labels: ["3", "4", "5", "6", "7", "8", "9", "10"], values: [8.4, 6.6, 12.2, 27, 25, 47, 38.3, 68.6] },
  { name: "A*", labels: ["3", "4", "5", "6", "7", "8", "9", "10"], values: [3.6, 6, 9.5, 17.8, 17.1, 29.2, 26.6, 51.1] },
], { x: 6.5, y: 1.35, w: 6.25, h: 3.6, chartColors: [P.slate, P.red], lineSize: 2.5, lineDataSymbolSize: 7,
  showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12, showTitle: true,
  title: "États développés selon le nombre de patients (moyenne de 10)", ...axis, objectName: "search-chart" });
s.addText([{ text: "A* : −31 % d'états, mais plus lent en temps réel ", options: { bold: true, breakLine: true } },
  { text: "(calcul de h coûteux). Même coût optimal sur 80/80 instances. Ratio de poids 3 : le glouton est sous-optimal sur 10 à 40 % des instances et l'optimum sacrifie un critique, d'où les poids lexicographiques." }],
  { x: 6.5, y: 5.1, w: 6.25, h: 1.6, fontSize: 14, color: P.ink, margin: 0, valign: "top", isTextBox: true, objectName: "search-note" });
s.addNotes("E4 – 1 min 30. Preuve de cohérence : les options ne font que diminuer quand U grandit, donc chaque minimum ne fait que croître. Rappeler l'expérience des poids : elle a changé notre conception.");

// 15b - threshold sensitivity
s = content("Sensibilité : le seuil de confiance est un vrai compromis", "Blocs 4 et 5", "E4");
s.addChart(pres.charts.LINE, [
  { name: "Rappel Critical (ML + DL + règles)", labels: ["0,5", "0,6", "0,7", "0,8", "0,9"], values: [0.885, 0.859, 0.808, 0.679, 0.487] },
  { name: "Précision des décisions USI", labels: ["0,5", "0,6", "0,7", "0,8", "0,9"], values: [0.734, 0.848, 0.851, 0.898, 0.927] },
  { name: "Rappel, preuve ML seule", labels: ["0,5", "0,6", "0,7", "0,8", "0,9"], values: [0.321, 0.231, 0.180, 0.154, 0.038] },
], { x: 0.6, y: 1.35, w: 7.4, h: 5.2, chartColors: [P.navy, P.teal, P.amber], lineSize: 2.5, lineDataSymbolSize: 7,
  valAxisMinVal: 0, valAxisMaxVal: 1, valAxisLabelFormatCode: "0.0", showLegend: true, legendPos: "b",
  legendFontFace: "+mn-lt", legendFontSize: 12, showTitle: true,
  title: "Décision RequiresICU sur 1 200 patients du test, selon le seuil τ des règles L01/L02", ...axis,
  objectName: "sens-chart" });
card(s, 8.3, 1.35, 4.45, 5.2, "Lecture", ["τ = 0,7 (fixé a priori) : rappel 0,808, précision 0,851",
  "Règles seules : 4 patients vers l'USI ; la fusion est indispensable",
  "Baisser τ : plus de critiques détectés, plus de lits USI occupés",
  "Choisir τ sur le test serait une fuite : à régler sur validation ou par un expert"], P.navy, { size: 16 });
s.addNotes("E4 – 1 min. Expérience experiments/threshold_sensitivity.py. Scénario 3 : avec τ = 0,5, l'USI est demandée dès t = 1. Aucune fausse alerte sur un patient Low ou Medium pour τ ≥ 0,6.");

// 12 - planning
s = content("Planification STRIPS : du quoi au comment", "Blocs 4 et 5", "E2");
code(s, 0.6, 1.35, 5.4, 5.35, [
  "Plan valide, 13 actions (scénario 1)",
  "",
  " 1 ReserveICUBed(P1,ICU1)",
  " 2 AssignDoctor(P1,D1)",
  " 3 UrgentEvaluation(P1,D1)",
  " 4 TransferToICU(P1,ICU1)",
  " 5 AssignNurse(P1,N1)",
  " 6 StartICUMonitoring(P1)",
  " 7 Reevaluate(P1,D1)",
  " 8 ReserveERBed(P2,ER1)",
  " 9 TransferToERBed(P2,ER1)",
  "10 AssignDoctor(P2,D2)",
  "11 StandardEvaluation(P2,D2)",
  "12 ReserveExamRoom(P3,EX1)",
  "13 ExamineInRoom(P3,EX1)"], 14);
card(s, 6.3, 1.35, 6.45, 1.75, "ReserveICUBed(p,b) : l'exemple de l'énoncé", [
  { text: "Pré : Allocated(p,b), Available(b), ICUBed(b), CriticalRisk(p)", options: { breakLine: true } },
  { text: "Effets : + ICUReserved(p,b), Holds(p,b) ; − Available(b)" }], P.navy, { size: 16 });
card(s, 6.3, 3.3, 6.45, 1.6, "A* sur les états STRIPS", ["h = ⌈buts restants / M⌉ : admissible, plan de longueur minimale",
  "À égalité : libérations, puis patients prioritaires"], P.teal, { size: 16 });
card(s, 6.3, 5.1, 6.45, 1.6, "Recherche ≠ planification", ["Recherche : quelle configuration (coût)",
  "Planification : quel ordre d'actions (préconditions)"], P.red, { size: 16 });
s.addNotes("E2 – 1 min 30. Le validateur est indépendant du planificateur : c'est lui qui détecte qu'un plan restant est devenu obsolète (scénario 2).");

// 13 - demo
pres.addSection({ title: "Démonstration" });
s = content("Démonstration en direct : 3 scénarios", "Démonstration", "E1");
const demos = [
  ["Scénario 1 : référence de l'énoncé", "P1, P2, P3 · 2 médecins · 2 lits · 1 USI", "Prédictions → faits → preuve → allocation P1 ← ICU1, D1, N1 → plan de 13 actions", "2 min", P.navy],
  ["Scénario 2 : P4 critique, puis panne de l'USI", "Événements à t=2 et t=4", "Replanification motivée × 2, modes dégradés signalés, P2 non servi (signalé)", "3 min", P.red],
  ["Scénario 3 : dégradation de P1", "5 mesures de l'énoncé, une par une", "Le DL déclenche l'USI une mesure avant le ML ; 3 mises à jour sans replanification", "2 min", P.teal],
];
demos.forEach(([t, sub, d, dur, col], i) => {
  const y = 1.4 + i * 1.65;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y, w: 12.15, h: 1.45, rectRadius: 0.08, fill: { color: P.mist },
    line: { color: P.mist }, objectName: id("demo-card") });
  s.addShape(pres.shapes.OVAL, { x: 0.85, y: y + 0.3, w: 0.85, h: 0.85, fill: { color: col }, line: { color: col }, objectName: id("demo-dot") });
  s.addText(String(i + 1), { x: 0.85, y: y + 0.3, w: 0.85, h: 0.85, fontSize: 24, bold: true, color: P.white, align: "center",
    valign: "middle", margin: 0, isTextBox: true, objectName: id("demo-num") });
  s.addText([{ text: t, options: { bold: true, fontSize: 18, color: col, breakLine: true } },
    { text: sub, options: { fontSize: 13, color: P.grey } }], { x: 2.0, y: y + 0.12, w: 4.3, h: 1.2, margin: 0,
    valign: "middle", isTextBox: true, objectName: id("demo-title") });
  s.addText(d, { x: 6.5, y: y + 0.12, w: 4.9, h: 1.2, fontSize: 14, color: P.ink, margin: 0, valign: "middle",
    isTextBox: true, objectName: id("demo-desc") });
  s.addText(dur, { x: 11.5, y: y + 0.12, w: 1.1, h: 1.2, fontFace: HEAD, fontSize: 22, bold: true, color: col,
    align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: id("demo-dur") });
});
s.addText("streamlit run emergency_agent/interface/streamlit_app.py   ·   plan B : results/scenarios/*.log",
  { x: 0.6, y: 6.4, w: 12.15, h: 0.4, fontFace: "Courier New", fontSize: 13, color: P.slate, margin: 0, isTextBox: true, objectName: "demo-cmd" });
s.addNotes("E1 pilote la démo et commente l'interface ; E3 commente les prédictions. Si l'interface échoue : ouvrir les journaux enregistrés (plan B), ou la CLI : python -m emergency_agent.interface.cli run scenarios/s2_new_critical_icu_down.json --short");

// 14 - scenario 2
s = content("Scénario 2 : l'agent abandonne un plan obsolète", "Démonstration", "E1");
const cyc = [
  ["t = 0", "Décision initiale", "P1 ← ICU1, D1, N1\nP2 ← ER1, D2 · P3 ← EX1\n13 actions", P.navy],
  ["t = 2", "P4 arrive : besoins changés", "DL_Risk(P4,Critical,1.0) ⇒ RequiresICU(P4)\nP1 garde ICU1 (continuité)\nP4 ← ER1 + MON1 (dégradé)", P.amber],
  ["t = 4", "ICU1 en panne + plan invalide", "StartICUMonitoring(P1) : InICU(P1) faux\nP1 ← ER1 + MON1, P4 ← ER2\nP2 non servi : signalé", P.red],
];
cyc.forEach(([t, h, d, col], i) => {
  const x = 0.6 + i * 4.1;
  s.addText(t, { x, y: 1.4, w: 3.85, h: 0.5, fontFace: HEAD, fontSize: 22, bold: true, color: col, margin: 0, isTextBox: true, objectName: id("cyc-t") });
  card(s, x, 2.0, 3.85, 2.6, h, d, col, { size: 17, titleSize: 18 });
  if (i < 2) arrow(s, x + 3.88, 3.3, x + 4.08, 3.3, { color: P.grey });
});
s.addText("Chaque replanification a un motif écrit dans le journal. Les manques ne sont jamais cachés : modes dégradés et besoins non servis apparaissent comme violations.",
  { x: 0.6, y: 4.95, w: 12.15, h: 0.9, fontSize: 18, color: P.ink, margin: 0, isTextBox: true, objectName: "sc2-note" });
s.addNotes("E1 – 1 min 30. Limite assumée : avec 2 médecins et 2 critiques, P2 ne peut pas avoir de médecin dans notre modèle (une ressource sert un seul patient).");

// 15 - scenario 3
s = content("Scénario 3 : le DL voit la dégradation une mesure plus tôt", "Démonstration", "E3");
s.addChart(pres.charts.LINE, [
  { name: "DL : P(Critical)", labels: ["t0", "t1", "t2", "t3", "t4", "t5"], values: [0.04, 0.50, 0.96, 0.99, 1.00, 1.00] },
  { name: "ML : P(Critical)", labels: ["t0", "t1", "t2", "t3", "t4", "t5"], values: [0.28, 0.31, 0.63, 0.78, 0.89, 0.88] },
  { name: "Seuil des règles L01/L02 (0,7)", labels: ["t0", "t1", "t2", "t3", "t4", "t5"], values: [0.7, 0.7, 0.7, 0.7, 0.7, 0.7] },
], { x: 0.6, y: 1.35, w: 7.4, h: 5.2, chartColors: [P.navy, P.amber, P.red], lineSize: 2.5, lineDataSymbolSize: 7,
  valAxisMinVal: 0, valAxisMaxVal: 1, valAxisLabelFormatCode: "0.0", showLegend: true, legendPos: "b",
  legendFontFace: "+mn-lt", legendFontSize: 12, showTitle: true, title: "Probabilité Critical de P1 à chaque mesure (journal réel)",
  ...axis, objectName: "sc3-chart" });
card(s, 8.3, 1.35, 4.45, 5.2, "Lecture", ["t1 : ML High 0,52 + douleur thoracique ⇒ urgence, cardiologue (règle L07)",
  "t2 : DL 0,96 ≥ 0,7 ⇒ CriticalRisk ⇒ USI : VacateBed(ER1), puis ReserveICUBed",
  "t3 : le ML atteindrait le seuil (0,78) seulement maintenant", "t3 à t5 : nouveaux faits, besoins inchangés : plan poursuivi"], P.navy, { size: 16 });
s.addNotes("E3 – 1 min 30. Le ML reste utile : c'est lui qui déclenche l'évaluation urgente à t1, quand le DL est sous le seuil. Aucun des deux ne suffit seul.");

// 16 - limits
pres.addSection({ title: "Conclusion" });
s = content("Limites et perspectives", "Conclusion");
card(s, 0.6, 1.35, 6.0, 5.35, "Limites", ["Données simulées : performances non cliniques",
  "Temps discret, une ressource pour un seul patient", "Allocation myope dans le temps (compensée par la replanification)",
  "Logique de Horn : incertitude gérée par des seuils", "A* exponentiel : testé jusqu'à 10 patients"], P.red, { size: 20 });
card(s, 6.85, 1.35, 5.9, 5.35, "Perspectives", ["Données réelles anonymisées (MIMIC-IV)", "Logique probabiliste ou réseaux bayésiens",
  "Planification temporelle (PDDL 2.1), ressources partagées", "Optimisation sur horizon glissant (MDP)", "PLNE pour passer à l'échelle"], P.teal, { size: 20 });
s.addNotes("Tous – 1 min. Montrer que nous connaissons les limites, avec des chiffres.");

// 17 - conclusion
s = pres.addSlide({ masterName: "TITRE", sectionTitle: "Conclusion" });
s.addText("La décision émerge de la coopération", { placeholder: "title" });
s.addText("Le ML et le DL estiment · la logique justifie · la recherche arbitre · la planification ordonne · l'agent s'adapte",
  { placeholder: "body" });
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.8, y: 5.6, w: 11.7, h: 0.9, rectRadius: 0.1, fill: { color: "22325A" },
  line: { color: P.red, width: 1.5 }, objectName: "disclaimer-box-end" });
s.addText("⚠  " + DISCLAIMER + "  Merci, questions ?", { x: 1.0, y: 5.6, w: 11.3, h: 0.9, fontSize: 16, color: P.white,
  valign: "middle", margin: 0, isTextBox: true, objectName: "disclaimer-end" });
s.addNotes("E1 conclut en 30 s, puis place aux questions.");

pres.writeFile({ fileName: OUT }).then((f) => console.log("written", f));
