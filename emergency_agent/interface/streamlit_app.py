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

from emergency_agent import DISCLAIMER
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

st.set_page_config(page_title="Emergency agent (simulation)", layout="wide")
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
    st.session_state.message = (f"Replanning: {trace.replan_reason}" if trace
                                else "Requirements unchanged and plan still valid: the agent continues its plan.")


# ------------------------------------------------------------------ sidebar
st.sidebar.header("Scenario")
scenario_file = st.sidebar.selectbox("File", SCENARIO_FILES, index=0)
algorithm = st.sidebar.selectbox("Search algorithm", ["astar", "ucs", "greedy"], index=0)
if st.sidebar.button("Load / reset", type="primary") or "agent" not in st.session_state:
    new_agent(scenario_file, algorithm)

agent: EmergencyAgent = st.session_state.agent
state = agent.state

st.sidebar.divider()
st.sidebar.header("Execution")
col_a, col_b = st.sidebar.columns(2)
if col_a.button("Next action"):
    agent.step()
    st.rerun()
if col_b.button("Run all"):
    agent.run(st.session_state.pending)
    st.session_state.pending = []
    st.rerun()
if st.session_state.pending:
    nxt = st.session_state.pending[0]
    st.sidebar.caption(f"Next scenario event (t={nxt.time}): {nxt.description}")
    if st.sidebar.button("Trigger next event"):
        perceive(st.session_state.pending.pop(0))
        st.rerun()

# ------------------------------------------------------------------- header
st.title("Integrated intelligent agent – simulated emergency department")
st.warning(f"⚠ {DISCLAIMER}")
if st.session_state.message:
    st.info(st.session_state.message)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Simulated time", state.time)
c2.metric("Deliberation cycles", len(agent.traces))
c3.metric("Actions executed", len(agent.executed))
c4.metric("Actions remaining", len(agent.remaining_steps()))

tabs = st.tabs(["State & input", "ML/DL predictions", "Knowledge base", "Search", "Plan", "Log"])

# ------------------------------------------------------------ state & input
with tabs[0]:
    left, right = st.columns(2)
    with left:
        st.subheader("Patients")
        st.dataframe(pd.DataFrame([{
            "id": p.id, "age": p.age, "status": p.status.value, "HR": p.vitals.heart_rate,
            "SBP": p.vitals.systolic_bp, "SpO2": p.vitals.spo2, "Temp": p.vitals.temperature,
            "RR": p.vitals.respiratory_rate, "measurements": len(p.vitals_history),
            "symptoms": ", ".join(s.value for s in p.symptoms)} for p in state.patients]), hide_index=True)
    with right:
        st.subheader("Resources")
        holder = {a.resource_id: a.patient_id for a in state.assignments}
        st.dataframe(pd.DataFrame([{
            "id": r.id, "type": r.kind.value, "specialty": r.specialty.value if r.specialty else "",
            "in service": r.operational, "assigned to": holder.get(r.id, "")} for r in state.resources]),
            hide_index=True)

    f1, f2, f3 = st.columns(3)
    with f1, st.form("add_patient"):
        st.markdown("**Add a patient**")
        pid = st.text_input("Identifier", value=f"P{len(state.patients) + 1}")
        age = st.number_input("Age", 0, 120, 60)
        hr = st.number_input("HR (/min)", 20, 250, 110)
        sbp = st.number_input("Systolic BP (mmHg)", 40, 260, 95)
        spo2 = st.number_input("SpO2 (%)", 50, 100, 90)
        temp = st.number_input("Temperature (°C)", 30.0, 45.0, 38.5, step=0.1)
        rr = st.number_input("RR (/min)", 4, 70, 24)
        symptoms = st.multiselect("Symptoms", [s.value for s in Symptom])
        history = st.text_area("Optional history (one measurement per line: HR,SBP,SpO2,T,RR)", "")
        if st.form_submit_button("Add"):
            try:
                rows = [list(map(float, l.split(","))) for l in history.strip().splitlines() if l.strip()]
                rows.append([hr, sbp, spo2, temp, rr])
                records = [VitalsRecord(t=i + 1, heart_rate=r[0], systolic_bp=r[1], spo2=r[2], temperature=r[3],
                                        respiratory_rate=r[4]) for i, r in enumerate(rows)]
                patient = Patient(id=pid, age=int(age), arrival_time=state.time,
                                  symptoms=[Symptom(s) for s in symptoms], vitals_history=records)
                perceive(PatientArrival(time=state.time, patient=patient, description="entered through the interface"))
                st.rerun()
            except (ValidationError, ValueError, IndexError) as exc:
                st.error(f"Invalid input: {exc}")
    with f2, st.form("resource_status"):
        st.markdown("**Resource availability**")
        rid = st.selectbox("Resource", [r.id for r in state.resources])
        operational = st.radio("Status", ["out of service", "in service"]) == "in service"
        if st.form_submit_button("Apply"):
            perceive(ResourceStatusChange(time=state.time, resource_id=rid, operational=operational,
                                          description="entered through the interface"))
            st.rerun()
    with f3, st.form("vitals"):
        st.markdown("**New vital signs**")
        target = st.selectbox("Patient", [p.id for p in state.patients])
        last = state.patient(target).vitals
        v_hr = st.number_input("HR", 20, 250, int(last.heart_rate))
        v_sbp = st.number_input("SBP", 40, 260, int(last.systolic_bp))
        v_spo2 = st.number_input("SpO2", 50, 100, int(last.spo2))
        v_temp = st.number_input("Temp", 30.0, 45.0, float(last.temperature), step=0.1)
        v_rr = st.number_input("RR", 4, 70, int(last.respiratory_rate))
        new_sym = st.multiselect("New symptoms", [s.value for s in Symptom])
        if st.form_submit_button("Save"):
            rec = VitalsRecord(t=state.patient(target).vitals_history[-1].t + 1, heart_rate=v_hr, systolic_bp=v_sbp,
                               spo2=v_spo2, temperature=v_temp, respiratory_rate=v_rr)
            perceive(VitalsUpdate(time=state.time, patient_id=target, record=rec,
                                  new_symptoms=[Symptom(s) for s in new_sym], description="entered through the interface"))
            st.rerun()

# --------------------------------------------------------------- predictions
with tabs[1]:
    st.caption("ML: latest snapshot (calibrated random forest). DL: sequence of vital signs (calibrated GRU). "
               "Each prediction becomes an ML_Risk / DL_Risk fact in the KB.")
    rows = [{"patient": p.patient_id, "source": p.source, "KB fact": str(p.to_fact()),
             **{k.value: round(v, 3) for k, v in p.probabilities.items()}}
            for p in sorted(agent.predictions.values(), key=lambda x: (x.patient_id, x.source))]
    st.dataframe(pd.DataFrame(rows), hide_index=True)

# --------------------------------------------------------------------- KB
with tabs[2]:
    base = agent.kb.base_facts()
    k1, k2 = st.columns(2)
    with k1:
        st.subheader("Base facts")
        st.dataframe(pd.DataFrame([{"fact": str(a), "origin": o.value} for a, o in
                                   sorted(base.items(), key=lambda kv: (kv[1].value, str(kv[0])))]), hide_index=True,
                     height=350)
    with k2:
        st.subheader("Derived facts (forward chaining)")
        st.dataframe(pd.DataFrame([{"fact": str(a), "rule": d.rule_id, "θ": d.theta} for a, d in
                                   sorted(agent.kb.derived().items(), key=lambda kv: str(kv[0]))]), hide_index=True,
                     height=350)
    st.subheader("Resolution query")
    query = st.text_input("Query (variables in lowercase)", "RequiresICU(x)")
    if query:
        try:
            q = parse_atom(query)
            res = refute(q, set(base), agent.kb.rules)
            st.code("\n".join(res.trace()), language="text")
            if q.is_ground() and agent.kb.holds(q):
                st.markdown("**Proof tree (forward chaining)**")
                st.code("\n".join(agent.kb.explain(q)), language="text")
        except SyntaxError as exc:
            st.error(f"Malformed query: {exc}")
    with st.expander("KB rules"):
        st.code("\n".join(f"{r.id}: {r}   # {r.description}" for r in agent.kb.rules), language="text")
    with st.expander("Perception facts generated from the state"):
        st.code("\n".join(map(str, state_to_facts(state))), language="text")

# ----------------------------------------------------------------- search
with tabs[3]:
    st.subheader("Requirements derived by the KB")
    st.dataframe(pd.DataFrame([{"patient": r.patient_id, "priority": r.priority.value,
                                "needs": ", ".join(n.kind.value + (f":{n.specialty.value}" if n.specialty else "")
                                                     for n in r.needs),
                                "justification": ", ".join(r.justification)} for r in agent.requirements]),
                 hide_index=True)
    a = agent.allocation
    if a:
        st.subheader(f"Selected allocation ({a.algorithm.upper()}, cost {a.cost:.2f})")
        st.dataframe(pd.DataFrame([{"patient": p, "resources": ", ".join(rs)} for p, rs in a.assignments.items()]),
                     hide_index=True)
        for v in a.violations:
            st.warning(v)
    if st.button("Compare UCS / A* / greedy on the current state"):
        cmp = []
        for alg in ("ucs", "astar", "greedy"):
            r = solve(AllocationProblem(state, agent.requirements, agent.objectives), alg)
            cmp.append({"algorithm": alg, "cost": round(r.cost, 2), "states expanded": r.stats.expanded,
                        "states generated": r.stats.generated, "time (ms)": round(r.stats.time_ms, 2)})
        st.dataframe(pd.DataFrame(cmp), hide_index=True)

# ------------------------------------------------------------------- plan
with tabs[4]:
    if agent.plan:
        st.caption(f"{'Valid' if agent.plan.valid else 'INVALID'} plan – {len(agent.plan.steps)} actions")
        st.dataframe(pd.DataFrame([{
            "#": i + 1, "status": "done" if i < agent.cursor else "to do", "action": str(s),
            "preconditions": ", ".join(s.preconditions), "add": ", ".join(s.add_effects),
            "delete": ", ".join(s.del_effects)} for i, s in enumerate(agent.plan.steps)]), hide_index=True)
        st.markdown("**Plan goal:** " + ", ".join(agent.plan.goal))

# -------------------------------------------------------------------- log
with tabs[5]:
    st.code(agent.log.text(), language="text")
