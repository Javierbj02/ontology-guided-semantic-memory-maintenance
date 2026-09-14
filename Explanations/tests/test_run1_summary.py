import importlib.util
import json
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "summarize_generation_run1.py"
spec = importlib.util.spec_from_file_location("run1_summary", SCRIPT)
summary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(summary)


@pytest.mark.parametrize("invalid", ["", "{", '{"case_id":"CG1_base_loss_clean","condition":"PC2","candidates":[]}'])
def test_report_retains_invalid_runs_and_counts_only_valid_candidates(tmp_path, monkeypatch, invalid):
    root = tmp_path / "outputs" / "generation_suite"
    case_id = "CG1_base_loss_clean"
    candidate = {
        "rank": 1,
        "event_type_label": "Displacement",
        "event_type_source": "inferred",
        "participants": ["PhysicalObject_Medicine1"],
        "location": None,
        "short_rationale": "The medicine moved during transport.",
        "operational_projection": {
            "event_class": "DUL.Event",
            "event_type": "EventType_Displacement",
            "participants": ["PhysicalObject_Medicine1"],
            "location": None,
        },
    }
    valid = json.dumps({"case_id": case_id, "condition": "PC1", "candidates": [candidate]})
    for condition, raw in (("PC1", valid), ("PC2", invalid)):
        directory = root / case_id / condition / "run_1"
        directory.mkdir(parents=True)
        (directory / "response__raw_output.txt").write_text(raw, encoding="utf-8")
    out = tmp_path / "results" / "summary.md"
    monkeypatch.setattr(summary, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(summary, "ROOT", root)
    monkeypatch.setattr(summary, "OUT_PATH", out)

    assert summary.main() == 0
    report = out.read_text(encoding="utf-8")
    assert "2 total, 1 schema-valid, 1 invalid" in report
    assert "## Invalid runs" in report
    assert "PC2/run_1/response__raw_output.txt" in report
    assert "- Displacement: 1" in report
    assert f"Source: `outputs/generation_suite/{case_id}/PC1/run_1/response__raw_output.txt`" in report
    assert str(tmp_path) not in report
