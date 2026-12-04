"""Interface tests: CLI commands and the Streamlit app (headless AppTest)."""

from __future__ import annotations

import pytest

from emergency_agent.config import ROOT_DIR, SCENARIOS_DIR
from emergency_agent.interface.cli import main
from emergency_agent.learning.dl.predictor import MODEL_PATH as DL_PATH
from emergency_agent.learning.ml.predictor import MODEL_PATH as ML_PATH

needs_models = pytest.mark.skipif(not (ML_PATH.exists() and DL_PATH.exists()), reason="trained models missing")


def test_cli_facts(capsys) -> None:
    main(["facts", str(SCENARIOS_DIR / "s1_reference.json")])
    out = capsys.readouterr().out
    assert "Simulation pédagogique" in out and "OxygenSaturation(P1,88)" in out


def test_cli_rejects_invalid_json(tmp_path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{"name": "x"}')
    with pytest.raises(SystemExit) as exc:
        main(["facts", str(bad)])
    assert exc.value.code == 2


@needs_models
def test_cli_prove(capsys) -> None:
    main(["prove", str(SCENARIOS_DIR / "s1_reference.json"), "RequiresICU(P1)"])
    out = capsys.readouterr().out
    assert "□" in out and "Conclusion : la KB implique RequiresICU(P1)" in out
    assert "Explication par chaînage avant" in out and "[règle R20" in out


@needs_models
def test_streamlit_app_loads_and_reacts_to_icu_failure() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT_DIR / "emergency_agent/interface/streamlit_app.py"), default_timeout=120)
    at.run()
    assert not at.exception
    assert any("Simulation pédagogique" in w.value for w in at.warning)
    # Mark ICU1 out of service through the form
    form_select = [s for s in at.selectbox if s.label == "Ressource"][0]
    form_select.set_value("ICU1")
    [r for r in at.radio if r.label == "État"][0].set_value("hors service")
    [b for b in at.button if b.label == "Appliquer"][0].click()
    at.run()
    assert not at.exception
    assert any("Replanification" in i.value and "ICU1" in i.value for i in at.info)
