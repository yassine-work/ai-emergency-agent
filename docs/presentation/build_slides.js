// Builds docs/presentation/defense.pptx (English slides for the defense).
// Usage:  npm install pptxgenjs@3  &&  node docs/presentation/build_slides.js
// All numbers come from results/ (seed 42); keep them in sync with the report.
const path = require("path");
const pptxgen = require("pptxgenjs");

const OUT = path.join(__dirname, "defense.pptx");
// Member names: edit docs/team_names.json (or run scripts/set_team_names.py), then rebuild.
const NAMES = require(path.join(__dirname, "..", "team_names.json"));
const MEMBERS = ["E1", "E2", "E3", "E4"].map((k) => (NAMES[k] && NAMES[k] !== k ? `${k} ${NAMES[k]}` : k)).join(" · ");
const P = {
  navy: "14213D", ink: "1B1F2A", red: "C1272D", teal: "0F7C80", amber: "D98E04",
  slate: "5B6C8F", mist: "EEF2F6", line: "C9D2DE", grey: "6B7280", white: "FFFFFF",
  green: "2E7D4F",
};
const HEAD = "Cambria", BODY = "Calibri";
const DISCLAIMER = "Educational decision-support simulation: no real medical diagnosis or treatment. Simulated data.";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.title = "Integrated Intelligent Agent for Emergency Management";
pres.subject = "GL4 AI - defense";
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
s.addText("Integrated Intelligent Agent for Emergency Management", { placeholder: "title" });
s.addText("GL4 – Artificial Intelligence · Defense · December 2026\n" + MEMBERS, { placeholder: "body" });
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.8, y: 5.6, w: 11.7, h: 0.9, rectRadius: 0.1, fill: { color: "22325A" },
  line: { color: P.red, width: 1.5 }, objectName: "disclaimer-box" });
s.addText("⚠  " + DISCLAIMER, { x: 1.0, y: 5.6, w: 11.3, h: 0.9, fontSize: 16, color: P.white, valign: "middle",
  margin: 0, isTextBox: true, objectName: "disclaimer" });
s.addNotes("E1 introduces the team and the outline. Stress the disclaimer: educational prototype, simulated data.");

// 2 - problem
s = content("A single question: making AI techniques cooperate", "Introduction");
s.addText("“How can different AI techniques cooperate within a single agent to make decisions in a complex and dynamic emergency environment?”",
  { x: 0.6, y: 1.35, w: 12.1, h: 0.9, fontFace: HEAD, fontSize: 20, italic: true, color: P.navy, margin: 0,
    isTextBox: true, objectName: "question" });
card(s, 0.6, 2.55, 3.85, 3.0, "Constraints", ["Scarce resources: 1 ICU bed, 2 physicians", "Patients who deteriorate",
  "Unexpected failures and arrivals", "Justifiable decisions"], P.red, { size: 18 });
card(s, 4.75, 2.55, 3.85, 3.0, "Our rules", ["No LLM, Python only", "Logic, search and planning written by us",
  "Real results only (seed 42)", "111 pytest tests"], P.teal, { size: 18 });
card(s, 8.9, 2.55, 3.85, 3.0, "Delivered", ["End-to-end agent", "Streamlit interface + CLI + JSON",
  "3 scenarios, 2 of them dynamic", "33-page LaTeX report"], P.navy, { size: 18 });
s.addNotes("E1 – 1 min. Read the question from the assignment, then the constraints. Announce: each technique has a role, none decides alone.");

// 3 - architecture
s = content("Architecture: each technique has a role", "Introduction");
box(s, 0.6, 1.5, 2.6, 1.0, "Block 1 Environment", "state, events", "F3F4F6");
box(s, 4.1, 1.5, 2.6, 1.0, "Perception facts", "state_to_facts", "E8EEFB");
box(s, 0.6, 3.0, 2.6, 1.0, "Block 3 ML", "snapshot → ML_Risk", "E6F4EA");
box(s, 0.6, 4.4, 2.6, 1.0, "Block 3 DL (GRU)", "sequence → DL_Risk", "E6F4EA");
box(s, 4.1, 3.0, 2.6, 2.4, "Block 2 KB", "34 Horn rules\nforward chaining\ntraced resolution\n→ requirements", "FDF0E1");
box(s, 7.6, 3.0, 2.6, 1.0, "Block 4 Search", "UCS / A* → allocation", "FBE7E8");
box(s, 7.6, 1.5, 2.6, 1.0, "Block 5 Planning", "STRIPS + A* + validator", "F1E8F5");
box(s, 7.6, 4.4, 2.6, 1.0, "Block 6 Orchestrator", "monitors, replans", "FFF6D6");
arrow(s, 3.2, 2.0, 4.1, 2.0, { label: "conversion" });
arrow(s, 5.4, 2.5, 5.4, 3.0);
arrow(s, 3.2, 3.5, 4.1, 3.5, { label: "evidence" });
arrow(s, 3.2, 4.9, 4.1, 4.9, { label: "evidence" });
arrow(s, 6.7, 3.5, 7.6, 3.5, { label: "needs" });
arrow(s, 8.9, 3.0, 8.9, 2.5);
arrow(s, 8.9, 4.4, 8.9, 4.0, { dash: "dash" });
card(s, 10.55, 1.5, 2.2, 3.9, "Reading", [
  "ML and DL estimate",
  "The KB interprets",
  "Search chooses",
  "Planning orders",
  "The agent monitors"], P.navy, { size: 16, titleSize: 17 });
s.addText("The blocks never call each other directly: they exchange pydantic contracts (Prediction → Requirement → Allocation → Plan).",
  { x: 0.6, y: 5.85, w: 12.1, h: 0.6, fontSize: 15, color: P.slate, margin: 0, isTextBox: true, objectName: "archi-note" });
s.addNotes("E1 – 1 min 30. Follow the flow: the environment gives facts; ML and DL produce evidence; the KB deduces requirements; search allocates; planning orders; the orchestrator restarts the cycle when needed.");

// 4 - deliberation cycle
pres.addSection({ title: "Blocks 1 and 6" });
s = content("Deliberation cycle: replan only when necessary", "Blocks 1 and 6", "E1");
const steps = [["1", "Perceive", "apply_event (pure) → ChangeSet"], ["2", "Re-predict", "only the affected patients"],
  ["3", "Reason", "facts regenerated, closure recomputed"], ["4", "Decide", "needs changed? resource? plan invalid?"],
  ["5", "Search + plan", "on the current state (continuity)"], ["6", "Execute", "preconditions checked before each action"]];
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
card(s, 0.6, 4.25, 6.0, 2.45, "Block 1: representation", ["HospitalState: patients, 6 resource types, assignments, care delivered",
  "Derived availability (in service ∧ not assigned), never stored", "Facts using the assignment's vocabulary: Age(P1,72), Type(ICU1,ICU)…"], P.navy, { size: 16 });
card(s, 6.85, 4.25, 5.9, 2.45, "Objectives → weighted cost", ["Lexicographic priority: 1 / 10 / 100 / 1000",
  "Unserved need: w × (10 + waiting)", "Degraded ICU: bed + monitor w×5, bed alone w×8", "Continuity of care: reassigning costs 4"], P.red, { size: 16 });
s.addNotes("E1 – 1 min 30. Step 4 is the heart of Block 6: three replanning triggers. Otherwise the agent continues its plan (scenario 3: 3 measurements out of 5 change nothing).");

// 5 - logic
pres.addSection({ title: "Block 2 - Logic" });
s = content("Block 2: a KB that deduces, and does not store conclusions", "Block 2 - Logic", "E2");
card(s, 0.6, 1.4, 5.9, 2.55, "Written by us", ["Robinson unification + occurs check", "Semi-naive forward chaining with derivations",
  "Resolution: set-of-support, unit preference, answer extraction", "Built-in predicates: Less, GreaterEq…"], P.navy, { size: 17 });
card(s, 0.6, 4.15, 5.9, 2.55, "34 rules, 5 families", ["Abstraction: SpO2 < 92 → Hypoxemia", "Risk: ChestPain ∧ LowBP → HighRisk (assignment)",
  "Learning: DL_Risk(x,Critical,p) ∧ p ≥ 0.7 → CriticalRisk", "Requirements: CriticalRisk → RequiresICU (assignment)"], P.teal, { size: 17 });
code(s, 6.8, 1.4, 5.95, 5.3, [
  "Forward chaining (scenario 1)",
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
s.addNotes("E2 – 1 min 30. Stress: conclusions are derived, a test refuses to insert a derived fact. Each derived fact keeps its rule and θ.");

// 6 - resolution
s = content("Resolution: RequiresICU(P1)? proven in 3 steps", "Block 2 - Logic", "E2");
code(s, 0.6, 1.4, 8.2, 5.3, [
  "C15 ¬RequiresICU(P1)                         [negated query]",
  "",
  "1. C15 + C14 [¬CriticalRisk(x) ∨ RequiresICU(x)]",
  "   θ = {x/P1}   ⇒  C16: ¬CriticalRisk(P1)",
  "",
  "2. C16 + C12 [CriticalRisk(x) ∨ ¬DL_Risk(x,Critical,p)",
  "              ∨ ¬GreaterEq(p,0.7)]",
  "   θ = {x/P1}   ⇒  C18: ¬DL_Risk(P1,Critical,p)",
  "                        ∨ ¬GreaterEq(p,0.7)",
  "",
  "3. C18 + C1 [DL_Risk(P1,Critical,0.99)]",
  "   θ = {p/0.99}",
  "   GreaterEq(0.99,0.7) = true: literal deleted",
  "   ⇒  C21: □",
  "",
  "The KB entails RequiresICU(P1)",
  "(4 clauses processed, 6 resolvents)"], 14);
card(s, 9.1, 1.4, 3.65, 5.3, "Why it is solid", ["Sound: each resolvent follows from its parents",
  "Complete for Horn clauses with the query as support", "Limit of 2000 steps: “unknown”, never “false”",
  "Test: resolution proves what forward chaining derives"], P.teal, { size: 16 });
s.addNotes("E2 – 1 min 30. Read the proof step by step. The built-in predicate is evaluated by procedural attachment. Query with a variable: RequiresICU(x) returns {x/P1} thanks to the Answer literal.");

// 7 - data
pres.addSection({ title: "Block 3 - Learning" });
s = content("Simulated data: making ML/DL complementarity measurable", "Block 3 - Learning", "E3");
stat(s, 0.6, 1.45, 2.9, "6,000", "simulated patients (seed 42)\n4,800 train / 1,200 test", P.navy);
stat(s, 3.7, 1.45, 2.9, "6.5 %", "Critical patients\n(deliberate imbalance)", P.red);
stat(s, 6.8, 1.45, 2.9, "0.636", "max F1 without the trend\n(oracle, hidden variables)", P.amber);
stat(s, 9.9, 1.45, 2.9, "0.889", "max F1 with the trend\n(oracle)", P.teal);
card(s, 0.6, 3.4, 6.0, 3.3, "Latent model", ["Hidden condition: decides which vital signs deviate",
  "Severity s_t = s0 + drift·t: improving / stable / deteriorating", "Label = projected severity: s_T + 3·max(drift,0) + 0.08·elderly",
  "Imperfections: 3 % missing values, 2 noise variables, 4 % label noise"], P.navy, { size: 16 });
card(s, 6.85, 3.4, 5.9, 3.3, "Acknowledged limitations", ["Circularity: the models recover the generator's rules",
  "DL advantage partly built in (the label depends on the trend)", "Thresholds inspired by NEWS2, not clinically validated",
  "No medical conclusion possible"], P.red, { size: 16 });
s.addNotes("E3 – 1 min 30. Why simulated data: no public dataset has snapshots + series + 4 classes for the same patients. The oracle shows that a snapshot tops out at 0.64.");

// 8 - ML
s = content("ML: calibrated random forest, close to the ceiling", "Block 3 - Learning", "E3");
s.addChart(pres.charts.BAR, [{ name: "Macro F1 (test)", labels: ["Log. reg.", "Tree", "Forest", "k-NN", "SVM"],
  values: [0.466, 0.476, 0.544, 0.530, 0.510] }], {
  x: 0.6, y: 1.35, w: 6.6, h: 4.0, barDir: "col", chartColors: [P.slate, P.slate, P.red, P.slate, P.slate],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", valAxisMinVal: 0, valAxisMaxVal: 0.7,
  showTitle: true, title: "Test macro F1 (before calibration), 5-fold CV for selection", showLegend: false, ...axis,
  objectName: "ml-chart" });
s.addText("Selection by permutation test (30 draws): arrival_hour and weight_kg discarded, as expected.",
  { x: 0.6, y: 5.55, w: 6.6, h: 0.9, fontSize: 14, color: P.slate, margin: 0, isTextBox: true, objectName: "ml-note" });
stat(s, 7.6, 1.45, 2.4, "0.560", "calibrated macro F1\n(oracle ceiling 0.636)", P.navy);
stat(s, 10.3, 1.45, 2.4, "0.026", "calibrated ECE\n(0.080 before)", P.teal);
card(s, 7.6, 3.45, 5.15, 3.25, "What we show honestly", ["Calibration: Critical recall 0.359 → 0.308",
  "On deteriorating patients: F1 only 0.344", "Errors almost all between neighbouring classes",
  "ML is one piece of evidence among others, never the only safeguard"], P.red, { size: 16 });
s.addNotes("E3 – 1 min 30. Selection on CV, not on the test set. Calibration is needed because the KB compares p with thresholds (L02: p ≥ 0.7).");

// 9 - DL
s = content("DL: a GRU that sees the trend", "Block 3 - Learning", "E3");
s.addChart(pres.charts.BAR, [
  { name: "Macro F1", labels: ["ML (forest)", "Trend (LR)", "GRU", "LSTM"], values: [0.560, 0.633, 0.763, 0.768] },
  { name: "F1 on deteriorating patients", labels: ["ML (forest)", "Trend (LR)", "GRU", "LSTM"], values: [0.344, 0.590, 0.706, 0.688] },
], { x: 0.6, y: 1.35, w: 7.3, h: 4.6, barDir: "col", barGrouping: "clustered", chartColors: [P.navy, P.red],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", dataLabelFontSize: 10, valAxisMinVal: 0,
  valAxisMaxVal: 0.9, showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12,
  showTitle: true, title: "Same test set of 1,200 patients", ...axis, objectName: "dl-chart" });
s.addText("LR = logistic regression on the slope and change of each vital sign. Snapshot only (LR): F1 0.473.", { x: 0.6, y: 6.05, w: 7.3, h: 0.4,
  fontSize: 12, color: P.grey, margin: 0, isTextBox: true, objectName: "dl-note" });
card(s, 8.2, 1.35, 4.55, 5.1, "Model choice", ["GRU with 32 units, 5,028 parameters, packed sequences",
  "Random truncation from 3 to 8 measurements: predicts from 4 measurements (F1 0.734)", "Weighted cross-entropy, early stopping on validation F1",
  "Temperature scaling: ECE 0.032 → 0.019", "Critical recall 0.872 versus 0.308 for ML", "Abstains with fewer than 2 measurements"], P.navy, { size: 16 });
s.addNotes("E3 – 1 min 30. The gain on deteriorating patients (0.344 → 0.706) is exactly the situation where an early warning matters. The “trend” baseline shows what a hand-computed trend brings.");

// 10 - GRU vs LSTM
s = content("GRU versus LSTM: 5 seeds rather than one", "Block 3 - Learning", "E3");
s.addChart(pres.charts.BAR, [
  { name: "GRU", labels: ["42", "1", "2", "3", "4"], values: [0.763, 0.766, 0.768, 0.765, 0.761] },
  { name: "LSTM", labels: ["42", "1", "2", "3", "4"], values: [0.768, 0.746, 0.742, 0.750, 0.769] },
], { x: 0.6, y: 1.35, w: 7.3, h: 5.1, barDir: "col", barGrouping: "clustered", chartColors: [P.navy, P.amber],
  valAxisMinVal: 0.70, valAxisMaxVal: 0.78, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000",
  dataLabelFontSize: 9, showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12,
  showTitle: true, title: "Macro F1 per seed (axis truncated at 0.70)", ...axis, objectName: "seed-chart" });
stat(s, 8.3, 1.45, 2.1, "0.765", "GRU\n± 0.003", P.navy);
stat(s, 10.6, 1.45, 2.1, "0.755", "LSTM\n± 0.012", P.amber);
card(s, 8.3, 3.5, 4.45, 2.95, "A cautious conclusion", ["Seed 42 alone: the LSTM looked better",
  "Over 5 seeds: GRU slightly better and 4× more stable", "20 % fewer parameters", "Small gap: chosen for stability"], P.navy, { size: 16 });
s.addNotes("E3 – 1 min. Typical question: why not a Transformer? 8 time steps and 4,800 sequences: oversized, risk of overfitting.");

// 11 - search
pres.addSection({ title: "Blocks 4 and 5" });
s = content("Search: optimal allocation with UCS and A*", "Blocks 4 and 5", "E4");
card(s, 0.6, 1.35, 5.6, 2.9, "Formulation", ["State (k, U): k patients decided, U resources committed",
  "Action: one option per patient (resource, degraded substitute or unserved)", "Goal: k = n, conflicts impossible by construction",
  "Symmetry breaking between identical resources"], P.navy, { size: 16 });
card(s, 0.6, 4.45, 5.6, 2.25, "Admissible and consistent heuristic", [
  "h = Σ minimum cost of each remaining patient, alone, on the free resources", "Conflicts relaxed: never overestimates"], P.teal, { size: 16 });
s.addChart(pres.charts.LINE, [
  { name: "UCS", labels: ["3", "4", "5", "6", "7", "8", "9", "10"], values: [8.4, 6.6, 12.2, 27, 25, 47, 38.3, 68.6] },
  { name: "A*", labels: ["3", "4", "5", "6", "7", "8", "9", "10"], values: [3.6, 6, 9.5, 17.8, 17.1, 29.2, 26.6, 51.1] },
], { x: 6.5, y: 1.35, w: 6.25, h: 3.6, chartColors: [P.slate, P.red], lineSize: 2.5, lineDataSymbolSize: 7,
  showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12, showTitle: true,
  title: "Expanded states by number of patients (mean of 10)", ...axis, objectName: "search-chart" });
s.addText([{ text: "A*: −31 % states, but slower in wall-clock time ", options: { bold: true, breakLine: true } },
  { text: "(computing h is expensive). Same optimal cost on 80/80 instances. Weight ratio 3: greedy is suboptimal on 10 to 40 % of instances and the optimum sacrifices a critical patient, hence lexicographic weights." }],
  { x: 6.5, y: 5.1, w: 6.25, h: 1.6, fontSize: 14, color: P.ink, margin: 0, valign: "top", isTextBox: true, objectName: "search-note" });
s.addNotes("E4 – 1 min 30. Consistency proof: the options can only shrink as U grows, so each minimum can only increase. Recall the weights experiment: it changed our design.");

// 15b - threshold sensitivity
s = content("Sensitivity: the confidence threshold is a real trade-off", "Blocks 4 and 5", "E4");
s.addChart(pres.charts.LINE, [
  { name: "Critical recall (ML + DL + rules)", labels: ["0.5", "0.6", "0.7", "0.8", "0.9"], values: [0.885, 0.859, 0.808, 0.679, 0.487] },
  { name: "Precision of ICU decisions", labels: ["0.5", "0.6", "0.7", "0.8", "0.9"], values: [0.734, 0.848, 0.851, 0.898, 0.927] },
  { name: "Recall, ML evidence only", labels: ["0.5", "0.6", "0.7", "0.8", "0.9"], values: [0.321, 0.231, 0.180, 0.154, 0.038] },
], { x: 0.6, y: 1.35, w: 7.4, h: 5.2, chartColors: [P.navy, P.teal, P.amber], lineSize: 2.5, lineDataSymbolSize: 7,
  valAxisMinVal: 0, valAxisMaxVal: 1, valAxisLabelFormatCode: "0.0", showLegend: true, legendPos: "b",
  legendFontFace: "+mn-lt", legendFontSize: 12, showTitle: true,
  title: "RequiresICU decision on 1,200 test patients, by threshold τ of rules L01/L02", ...axis,
  objectName: "sens-chart" });
card(s, 8.3, 1.35, 4.45, 5.2, "Reading", ["τ = 0.7 (fixed a priori): recall 0.808, precision 0.851",
  "Rules alone: 4 patients sent to ICU; fusion is essential",
  "Lower τ: more critical patients detected, more ICU beds occupied",
  "Choosing τ on the test set would be leakage: tune on validation or by an expert"], P.navy, { size: 16 });
s.addNotes("E4 – 1 min. Experiment experiments/threshold_sensitivity.py. Scenario 3: with τ = 0.5, ICU is requested from t = 1. No false alarm on a Low or Medium patient for τ ≥ 0.6.");

// 12 - planning
s = content("STRIPS planning: from what to how", "Blocks 4 and 5", "E2");
code(s, 0.6, 1.35, 5.4, 5.35, [
  "Valid plan, 13 actions (scenario 1)",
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
card(s, 6.3, 1.35, 6.45, 1.75, "ReserveICUBed(p,b): the assignment's example", [
  { text: "Pre: Allocated(p,b), Available(b), ICUBed(b), CriticalRisk(p)", options: { breakLine: true } },
  { text: "Effects: + ICUReserved(p,b), Holds(p,b); − Available(b)" }], P.navy, { size: 16 });
card(s, 6.3, 3.3, 6.45, 1.6, "A* over STRIPS states", ["h = ⌈remaining goals / M⌉: admissible, minimal-length plan",
  "On ties: releases first, then high-priority patients"], P.teal, { size: 16 });
card(s, 6.3, 5.1, 6.45, 1.6, "Search ≠ planning", ["Search: which configuration (cost)",
  "Planning: which order of actions (preconditions)"], P.red, { size: 16 });
s.addNotes("E2 – 1 min 30. The validator is independent of the planner: it is what detects that a remaining plan has become obsolete (scenario 2).");

// 13 - demo
pres.addSection({ title: "Demonstration" });
s = content("Live demonstration: 3 scenarios", "Demonstration", "E1");
const demos = [
  ["Scenario 1: reference case from the assignment", "P1, P2, P3 · 2 physicians · 2 beds · 1 ICU", "Predictions → facts → proof → allocation P1 ← ICU1, D1, N1 → 13-action plan", "2 min", P.navy],
  ["Scenario 2: critical P4, then ICU failure", "Events at t=2 and t=4", "Justified replanning × 2, degraded modes reported, P2 unserved (reported)", "3 min", P.red],
  ["Scenario 3: deterioration of P1", "5 measurements from the assignment, one by one", "DL triggers ICU one measurement before ML; 3 updates without replanning", "2 min", P.teal],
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
s.addText("streamlit run emergency_agent/interface/streamlit_app.py   ·   plan B: results/scenarios/*.log",
  { x: 0.6, y: 6.4, w: 12.15, h: 0.4, fontFace: "Courier New", fontSize: 13, color: P.slate, margin: 0, isTextBox: true, objectName: "demo-cmd" });
s.addNotes("E1 drives the demo and comments on the interface; E3 comments on the predictions. If the interface fails: open the saved logs (plan B), or the CLI: python -m emergency_agent.interface.cli run scenarios/s2_new_critical_icu_down.json --short");

// 14 - scenario 2
s = content("Scenario 2: the agent drops an obsolete plan", "Demonstration", "E1");
const cyc = [
  ["t = 0", "Initial decision", "P1 ← ICU1, D1, N1\nP2 ← ER1, D2 · P3 ← EX1\n13 actions", P.navy],
  ["t = 2", "P4 arrives: needs changed", "DL_Risk(P4,Critical,1.0) ⇒ RequiresICU(P4)\nP1 keeps ICU1 (continuity)\nP4 ← ER1 + MON1 (degraded)", P.amber],
  ["t = 4", "ICU1 fails + plan invalid", "StartICUMonitoring(P1): InICU(P1) false\nP1 ← ER1 + MON1, P4 ← ER2\nP2 unserved: reported", P.red],
];
cyc.forEach(([t, h, d, col], i) => {
  const x = 0.6 + i * 4.1;
  s.addText(t, { x, y: 1.4, w: 3.85, h: 0.5, fontFace: HEAD, fontSize: 22, bold: true, color: col, margin: 0, isTextBox: true, objectName: id("cyc-t") });
  card(s, x, 2.0, 3.85, 2.6, h, d, col, { size: 17, titleSize: 18 });
  if (i < 2) arrow(s, x + 3.88, 3.3, x + 4.08, 3.3, { color: P.grey });
});
s.addText("Every replanning has a trigger written in the log. Shortfalls are never hidden: degraded modes and unserved needs appear as violations.",
  { x: 0.6, y: 4.95, w: 12.15, h: 0.9, fontSize: 18, color: P.ink, margin: 0, isTextBox: true, objectName: "sc2-note" });
s.addNotes("E1 – 1 min 30. Acknowledged limitation: with 2 physicians and 2 critical patients, P2 cannot get a physician in our model (a resource serves a single patient).");

// 15 - scenario 3
s = content("Scenario 3: DL sees the deterioration one measurement earlier", "Demonstration", "E3");
s.addChart(pres.charts.LINE, [
  { name: "DL : P(Critical)", labels: ["t0", "t1", "t2", "t3", "t4", "t5"], values: [0.04, 0.50, 0.96, 0.99, 1.00, 1.00] },
  { name: "ML : P(Critical)", labels: ["t0", "t1", "t2", "t3", "t4", "t5"], values: [0.28, 0.31, 0.63, 0.78, 0.89, 0.88] },
  { name: "Threshold of rules L01/L02 (0.7)", labels: ["t0", "t1", "t2", "t3", "t4", "t5"], values: [0.7, 0.7, 0.7, 0.7, 0.7, 0.7] },
], { x: 0.6, y: 1.35, w: 7.4, h: 5.2, chartColors: [P.navy, P.amber, P.red], lineSize: 2.5, lineDataSymbolSize: 7,
  valAxisMinVal: 0, valAxisMaxVal: 1, valAxisLabelFormatCode: "0.0", showLegend: true, legendPos: "b",
  legendFontFace: "+mn-lt", legendFontSize: 12, showTitle: true, title: "P1's Critical probability at each measurement (real log)",
  ...axis, objectName: "sc3-chart" });
card(s, 8.3, 1.35, 4.45, 5.2, "Reading", ["t1: ML High 0.52 + chest pain ⇒ urgent, cardiologist (rule L07)",
  "t2: DL 0.96 ≥ 0.7 ⇒ CriticalRisk ⇒ ICU: VacateBed(ER1), then ReserveICUBed",
  "t3: only now would ML reach the threshold (0.78)", "t3 to t5: new facts, needs unchanged: plan continues"], P.navy, { size: 16 });
s.addNotes("E3 – 1 min 30. ML remains useful: it triggers the urgent evaluation at t1, when DL is below the threshold. Neither is enough on its own.");

// 16 - limits
pres.addSection({ title: "Conclusion" });
s = content("Limitations and future work", "Conclusion");
card(s, 0.6, 1.35, 6.0, 5.35, "Limitations", ["Simulated data: non-clinical performance",
  "Discrete time, one resource per patient", "Allocation myopic in time (offset by replanning)",
  "Horn logic: uncertainty handled by thresholds", "Exponential A*: tested up to 10 patients"], P.red, { size: 20 });
card(s, 6.85, 1.35, 5.9, 5.35, "Future work", ["Real anonymised data (MIMIC-IV)", "Probabilistic logic or Bayesian networks",
  "Temporal planning (PDDL 2.1), shared resources", "Receding-horizon optimisation (MDP)", "ILP to scale up"], P.teal, { size: 20 });
s.addNotes("All – 1 min. Show that we know the limitations, with numbers.");

// 17 - conclusion
s = pres.addSlide({ masterName: "TITRE", sectionTitle: "Conclusion" });
s.addText("The decision emerges from cooperation", { placeholder: "title" });
s.addText("ML and DL estimate · logic justifies · search arbitrates · planning orders · the agent adapts",
  { placeholder: "body" });
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.8, y: 5.6, w: 11.7, h: 0.9, rectRadius: 0.1, fill: { color: "22325A" },
  line: { color: P.red, width: 1.5 }, objectName: "disclaimer-box-end" });
s.addText("⚠  " + DISCLAIMER + "  Thank you, questions?", { x: 1.0, y: 5.6, w: 11.3, h: 0.9, fontSize: 16, color: P.white,
  valign: "middle", margin: 0, isTextBox: true, objectName: "disclaimer-end" });
s.addNotes("E1 concludes in 30 s, then over to questions.");

pres.writeFile({ fileName: OUT }).then((f) => console.log("written", f));
