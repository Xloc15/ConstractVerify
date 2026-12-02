import json
import runpy
import sys
from pathlib import Path


def test_single_case_replay_with_current_knowledge(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[3]
    output = tmp_path / "report.json"
    # No child process or local credentials needed for this offline CLI test.
    monkeypatch.syspath_prepend(str(root / "evaluation"))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(root / "evaluation/run_extraction.py"),
            "--mode",
            "replay",
            "--backend",
            "gemini",
            "--case",
            "case01_clean",
            "--env-file",
            str(tmp_path / "absent.env"),
            "--output",
            str(output),
        ],
    )
    runpy.run_path(str(root / "evaluation/run_extraction.py"), run_name="__main__")
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["backend"] == "replay"
    assert report["is_real_accuracy_measurement"] is False
    assert [c["case"] for c in report["cases"]] == ["case01_clean"]
    assert report["cases"][0]["correct"] == report["cases"][0]["total"]
