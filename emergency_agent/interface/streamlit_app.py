"""Streamlit web interface of the agent.

Run:  streamlit run emergency_agent/interface/streamlit_app.py

Every form produces a validated contract object (``PatientArrival``,
``ResourceStatusChange``, ``VitalsUpdate``) which the agent perceives. The
agent converts it into KB facts, re-predicts, reasons, and re-plans if needed.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from emergency_agent import DISCLAIMER_FR
from emergency_agent.agent import EmergencyAgent
from emergency_agent.config import SCENARIOS_DIR
from emergency_agent.contracts import (
    Patient,
    PatientArrival,
    ResourceStatusChange,
    Symptom,
    VitalsRecord,
    VitalsUpdate,
    load_scenario,
)
from emergency_agent.environment import state_to_facts
from emergency_agent.logic import parse_atom, refute
from emergency_agent.search import AllocationProblem, solve

st.set_page_config(page_title="Agent urgences (simulation)", layout="wide")
SCENARIO_FILES = sorted(p.name for p in SCENARIOS_DIR.glob("*.json"))


def new_agent(scenario_file: str, algorithm: str) -> None:
    """(Re)initialise the agent from a scenario file."""
    sc = load_scenario(SCENARIOS_DIR / scenario_file)
    agent = EmergencyAgent.with_trained_models(sc.initial_state, algorithm=algorithm)
    agent.log.title(sc.name, sc.description)
    agent.start()
    st.session_state.agent = agent
    st.session_state.pending = list(sc.events)
    st.session_state.scenario = sc
    st.session_state.message = None


def perceive(event) -> None:
    """Send an event to the agent and record what happened."""
    agent: EmergencyAgent = st.session_state.agent
    trace = agent.perceive(event)
    st.session_state.message = (f"Replanification : {trace.replan_reason}" if trace
                                else "Besoins inchangés et plan toujours valide : l'agent poursuit son plan.")


# ------------------------------------------------------------------ sidebar
st.sidebar.header("Scénario")
scenario_file = st.sidebar.selectbox("Fichier", SCENARIO_FILES, index=0)
algorithm = st.sidebar.selectbox("Algorithme de recherche", ["astar", "ucs", "greedy"], index=0)
if st.sidebar.button("Charger / réinitialiser", type="primary") or "agent" not in st.session_state:
    new_agent(scenario_file, algorithm)

agent: EmergencyAgent = st.session_state.agent
state = agent.state

st.sidebar.divider()
st.sidebar.header("Exécution")
col_a, col_b = st.sidebar.columns(2)
if col_a.button("Action suivante"):
    agent.step()
    st.rerun()
if col_b.button("Tout exécuter"):
    agent.run(st.session_state.pending)
    st.session_state.pending = []
    st.rerun()
if st.session_state.pending:
    nxt = st.session_state.pending[0]
    st.sidebar.caption(f"Prochain événement du scénario (t={nxt.time}) : {nxt.description}")
    if st.sidebar.button("Déclencher l'événement suivant"):
        perceive(st.session_state.pending.pop(0))
        st.rerun()

# ------------------------------------------------------------------- header
st.title("Agent intelligent intégré – service d'urgences simulé")
st.warning(f"⚠ {DISCLAIMER_FR}")
if st.session_state.message:
    st.info(st.session_state.message)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Temps simulé", state.time)
c2.metric("Cycles de délibération", len(agent.traces))
c3.metric("Actions exécutées", len(agent.executed))
c4.metric("Actions restantes", len(agent.remaining_steps()))

tabs = st.tabs(["État & saisie", "Prédictions ML/DL", "Base de connaissances", "Recherche", "Plan", "Journal"])

# ------------------------------------------------------------ state & input
with tabs[0]:
    left, right = st.columns(2)
    with left:
        st.subheader("Patients")
        st.dataframe(pd.DataFrame([{
            "id": p.id, "âge": p.age, "statut": p.status.value, "FC": p.vitals.heart_rate,
            "TAS": p.vitals.systolic_bp, "SpO2": p.vitals.spo2, "T°": p.vitals.temperature,
            "FR": p.vitals.respiratory_rate, "mesures": len(p.vitals_history),
            "symptômes": ", ".join(s.value for s in p.symptoms)} for p in state.patients]), hide_index=True)
    with right:
        st.subheader("Ressources")
        holder = {a.resource_id: a.patient_id for a in state.assignments}
        st.dataframe(pd.DataFrame([{
            "id": r.id, "type": r.kind.value, "spécialité": r.specialty.value if r.specialty else "",
            "en service": r.operational, "affectée à": holder.get(r.id, "")} for r in state.resources]),
            hide_index=True)

    f1, f2, f3 = st.columns(3)
    with f1, st.form("add_patient"):
        st.markdown("**Ajouter un patient**")
        pid = st.text_input("Identifiant", value=f"P{len(state.patients) + 1}")
        age = st.number_input("Âge", 0, 120, 60)
        hr = st.number_input("FC (/min)", 20, 250, 110)
        sbp = st.number_input("TA systolique (mmHg)", 40, 260, 95)
        spo2 = st.number_input("SpO2 (%)", 50, 100, 90)
        temp = st.number_input("Température (°C)", 30.0, 45.0, 38.5, step=0.1)
        rr = st.number_input("FR (/min)", 4, 70, 24)
        symptoms = st.multiselect("Symptômes", [s.value for s in Symptom])
        history = st.text_area("Historique optionnel (une mesure par ligne : FC,TAS,SpO2,T,FR)", "")
        if st.form_submit_button("Ajouter"):
            try:
                rows = [list(map(float, l.split(","))) for l in history.strip().splitlines() if l.strip()]
                rows.append([hr, sbp, spo2, temp, rr])
                records = [VitalsRecord(t=i + 1, heart_rate=r[0], systolic_bp=r[1], spo2=r[2], temperature=r[3],
                                        respiratory_rate=r[4]) for i, r in enumerate(rows)]
                patient = Patient(id=pid, age=int(age), arrival_time=state.time,
                                  symptoms=[Symptom(s) for s in symptoms], vitals_history=records)
                perceive(PatientArrival(time=state.time, patient=patient, description="saisie via l'interface"))
                st.rerun()
            except (ValidationError, ValueError, IndexError) as exc:
                st.error(f"Saisie invalide : {exc}")
    with f2, st.form("resource_status"):
        st.markdown("**Disponibilité d'une ressource**")
        rid = st.selectbox("Ressource", [r.id for r in state.resources])
        operational = st.radio("État", ["hors service", "en service"]) == "en service"
        if st.form_submit_button("Appliquer"):
            perceive(ResourceStatusChange(time=state.time, resource_id=rid, operational=operational,
                                          description="saisie via l'interface"))
            st.rerun()
    with f3, st.form("vitals"):
        st.markdown("**Nouvelles constantes**")
        target = st.selectbox("Patient", [p.id for p in state.patients])
        last = state.patient(target).vitals
        v_hr = st.number_input("FC", 20, 250, int(last.heart_rate))
        v_sbp = st.number_input("TAS", 40, 260, int(last.systolic_bp))
        v_spo2 = st.number_input("SpO2", 50, 100, int(last.spo2))
        v_temp = st.number_input("T°", 30.0, 45.0, float(last.temperature), step=0.1)
        v_rr = st.number_input("FR", 4, 70, int(last.respiratory_rate))
        new_sym = st.multiselect("Nouveaux symptômes", [s.value for s in Symptom])
        if st.form_submit_button("Enregistrer"):
            rec = VitalsRecord(t=state.patient(target).vitals_history[-1].t + 1, heart_rate=v_hr, systolic_bp=v_sbp,
                               spo2=v_spo2, temperature=v_temp, respiratory_rate=v_rr)
            perceive(VitalsUpdate(time=state.time, patient_id=target, record=rec,
                                  new_symptoms=[Symptom(s) for s in new_sym], description="saisie via l'interface"))
            st.rerun()

# --------------------------------------------------------------- predictions
with tabs[1]:
    st.caption("ML : dernier instantané (forêt aléatoire calibrée). DL : séquence des constantes (GRU calibré). "
               "Chaque prédiction devient un fait ML_Risk / DL_Risk de la KB.")
    rows = [{"patient": p.patient_id, "source": p.source, "fait KB": str(p.to_fact()),
             **{k.value: round(v, 3) for k, v in p.probabilities.items()}}
            for p in sorted(agent.predictions.values(), key=lambda x: (x.patient_id, x.source))]
    st.dataframe(pd.DataFrame(rows), hide_index=True)

# --------------------------------------------------------------------- KB
with tabs[2]:
    base = agent.kb.base_facts()
    k1, k2 = st.columns(2)
    with k1:
        st.subheader("Faits de base")
        st.dataframe(pd.DataFrame([{"fait": str(a), "origine": o.value} for a, o in
                                   sorted(base.items(), key=lambda kv: (kv[1].value, str(kv[0])))]), hide_index=True,
                     height=350)
    with k2:
        st.subheader("Faits dérivés (chaînage avant)")
        st.dataframe(pd.DataFrame([{"fait": str(a), "règle": d.rule_id, "θ": d.theta} for a, d in
                                   sorted(agent.kb.derived().items(), key=lambda kv: str(kv[0]))]), hide_index=True,
                     height=350)
    st.subheader("Requête par résolution")
    query = st.text_input("Requête (variables en minuscules)", "RequiresICU(x)")
    if query:
        try:
            q = parse_atom(query)
            res = refute(q, set(base), agent.kb.rules)
            st.code("\n".join(res.trace()), language="text")
            if q.is_ground() and agent.kb.holds(q):
                st.markdown("**Arbre de preuve (chaînage avant)**")
                st.code("\n".join(agent.kb.explain(q)), language="text")
        except SyntaxError as exc:
            st.error(f"Requête mal formée : {exc}")
    with st.expander("Règles de la KB"):
        st.code("\n".join(f"{r.id}: {r}   # {r.description}" for r in agent.kb.rules), language="text")
    with st.expander("Faits de perception générés depuis l'état"):
        st.code("\n".join(map(str, state_to_facts(state))), language="text")

# ----------------------------------------------------------------- search
with tabs[3]:
    st.subheader("Besoins dérivés par la KB")
    st.dataframe(pd.DataFrame([{"patient": r.patient_id, "priorité": r.priority.value,
                                "besoins": ", ".join(n.kind.value + (f":{n.specialty.value}" if n.specialty else "")
                                                     for n in r.needs),
                                "justification": ", ".join(r.justification)} for r in agent.requirements]),
                 hide_index=True)
    a = agent.allocation
    if a:
        st.subheader(f"Allocation retenue ({a.algorithm.upper()}, coût {a.cost:.2f})")
        st.dataframe(pd.DataFrame([{"patient": p, "ressources": ", ".join(rs)} for p, rs in a.assignments.items()]),
                     hide_index=True)
        for v in a.violations:
            st.warning(v)
    if st.button("Comparer UCS / A* / glouton sur l'état courant"):
        cmp = []
        for alg in ("ucs", "astar", "greedy"):
            r = solve(AllocationProblem(state, agent.requirements, agent.objectives), alg)
            cmp.append({"algorithme": alg, "coût": round(r.cost, 2), "états développés": r.stats.expanded,
                        "états générés": r.stats.generated, "temps (ms)": round(r.stats.time_ms, 2)})
        st.dataframe(pd.DataFrame(cmp), hide_index=True)

# ------------------------------------------------------------------- plan
with tabs[4]:
    if agent.plan:
        st.caption(f"Plan {'valide' if agent.plan.valid else 'INVALIDE'} – {len(agent.plan.steps)} actions")
        st.dataframe(pd.DataFrame([{
            "n°": i + 1, "statut": "fait" if i < agent.cursor else "à faire", "action": str(s),
            "préconditions": ", ".join(s.preconditions), "ajouts": ", ".join(s.add_effects),
            "suppressions": ", ".join(s.del_effects)} for i, s in enumerate(agent.plan.steps)]), hide_index=True)
        st.markdown("**But du plan :** " + ", ".join(agent.plan.goal))

# ---------------------------------------------------------------- journal
with tabs[5]:
    st.code(agent.log.text(), language="text")
