"""Standalone Hưng evaluation harness; not an application pipeline.
Run with backend/.venv/Scripts/python evaluation/run_extraction.py --mode replay.
Real mode needs VISION_LLM and the matching <PROVIDER>_API_KEY (see .env.example).
"""
import argparse
import json
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import yaml  # noqa: E402
from app.contracts.extraction import ExtractionResult  # noqa: E402
from app.contracts.ingest import UploadedFile  # noqa: E402
from app.contracts.intake import IntakeKnowledge  # noqa: E402
from app.modules.extraction.service import run as extract  # noqa: E402
from app.modules.ingest.service import run as ingest  # noqa: E402
from app.config import Settings  # noqa: E402
from app.pipeline.factory import llm_chain  # noqa: E402
from extraction_metrics import compare  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["real", "replay"], default="replay")
    parser.add_argument("--dataset", type=Path, default=ROOT / "backend/tests/fixtures/cases")
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation/results/extraction.json")
    args = parser.parse_args()
    def read(name):
        return yaml.safe_load((ROOT / "knowledge" / name).read_text(encoding="utf-8"))
    kb = SimpleNamespace(intake=IntakeKnowledge(**read("product_rules.yaml"),
        money_units=read("lexicon/money_units.yaml")["units"],
        signal_keywords=read("scope.yaml")["signal_keywords"],
        pii_patterns=read("lexicon/pii_patterns.yaml")["patterns"],
        templates=read("templates/extraction.vi.yaml")))
    client = None
    if args.mode == "real":
        client = llm_chain(Settings(), "vision")
        if client is None:
            sys.exit("Chưa cấu hình VISION_LLM / API key (xem .env.example)")
    report = {"mode": args.mode, "is_real_accuracy_measurement": args.mode == "real", "cases": []}
    for folder in sorted(args.dataset.iterdir()):
        if not (folder / "extraction.json").exists():
            continue
        expected = ExtractionResult.model_validate_json((folder / "extraction.json").read_text(encoding="utf-8"))
        started = time.perf_counter()
        try:
            class ReplayClient:
                model = "authored-replay"
                def complete(self, *, response_model, **kwargs):
                    return response_model.model_validate_json((folder / "vision.json").read_text(encoding="utf-8"))
            with tempfile.TemporaryDirectory(prefix="constractverify-evaluation-") as temporary:
                uploads = []
                for i, image in enumerate(sorted((folder / "images").iterdir())):
                    target = Path(temporary) / f"{i}{image.suffix}"
                    target.write_bytes(image.read_bytes())
                    uploads.append(UploadedFile(path=str(target), name=target.name))
                pages = ingest(uploads, list(range(len(uploads))))
                actual = extract(pages, client or ReplayClient(), kb)
            report["cases"].append({"case": folder.name, "seconds": time.perf_counter()-started, **compare(actual, expected)})
        except Exception as exc:
            # Avoid logging response bodies, images, credentials or contract text.
            report["cases"].append({"case": folder.name, "error": getattr(exc, "code", type(exc).__name__)})
    if not report["cases"]:
        raise SystemExit("No evaluation cases found")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if any("error" in result for result in report["cases"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
