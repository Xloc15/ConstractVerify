"""Standalone Hưng evaluation harness; not an application pipeline.
Run with backend/.venv/Scripts/python evaluation/run_extraction.py --mode replay.
Real mode uses the selected vendor key/model; see docs/GEMINI_SETUP.md.
"""

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from extraction_metrics import compare  # noqa: E402

from app.contracts.extraction import ExtractionResult  # noqa: E402
from app.contracts.ingest import UploadedFile  # noqa: E402
from app.modules.extraction.service import run as extract  # noqa: E402
from app.modules.ingest.service import run as ingest  # noqa: E402
from app.platform.knowledge.loader import load_knowledge  # noqa: E402
from app.platform.llm.providers.gemini import GeminiClient  # noqa: E402
from app.platform.llm.providers.openai import OpenAIVisionClient  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["real", "replay"], default="replay")
    parser.add_argument(
        "--case", help="Run only this case folder (recommended for first real call)"
    )
    parser.add_argument("--backend", choices=["openai", "gemini"], default=None)
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--dataset", type=Path, default=ROOT / "backend/tests/fixtures/cases")
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation/results/extraction.json")
    args = parser.parse_args()
    load_dotenv(args.env_file, override=False)
    backend = args.backend or os.environ.get("LLM_BACKEND", "openai")

    kb = load_knowledge(ROOT / "knowledge")
    client = None
    if args.mode == "real":
        if backend == "gemini":
            client = GeminiClient(
                api_key=os.environ.get("GEMINI_API_KEY", ""),
                model=os.environ.get("GEMINI_VISION_MODEL", "gemini-3.5-flash-lite"),
                timeout=float(os.environ.get("VISION_TIMEOUT_S", "60")),
            )
        else:
            client = OpenAIVisionClient(
                api_key=os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY", ""),
                model=os.environ.get("OPENAI_VISION_MODEL", ""),
                timeout=float(os.environ.get("VISION_TIMEOUT_S", "60")),
            )
    report = {
        "mode": args.mode,
        "backend": backend if client else "replay",
        "model": client.model if client else "authored-replay",
        "is_real_accuracy_measurement": args.mode == "real",
        "cases": [],
    }
    for folder in sorted(args.dataset.iterdir()):
        if args.case and folder.name != args.case:
            continue
        if not (folder / "extraction.json").exists():
            continue
        expected = ExtractionResult.model_validate_json(
            (folder / "extraction.json").read_text(encoding="utf-8")
        )
        started = time.perf_counter()
        try:

            class ReplayClient:
                model = "authored-replay"

                def __init__(self, folder):
                    self.folder = folder

                def complete(self, *, response_model, **kwargs):
                    return response_model.model_validate_json(
                        (self.folder / "vision.json").read_text(encoding="utf-8")
                    )

            with tempfile.TemporaryDirectory(prefix="constractverify-evaluation-") as temporary:
                uploads = []
                for i, image in enumerate(sorted((folder / "images").iterdir())):
                    target = Path(temporary) / f"{i}{image.suffix}"
                    target.write_bytes(image.read_bytes())
                    uploads.append(UploadedFile(path=str(target), name=target.name))
                pages = ingest(uploads, list(range(len(uploads))))
                actual = extract(pages, client or ReplayClient(folder), kb)
            report["cases"].append(
                {
                    "case": folder.name,
                    "seconds": time.perf_counter() - started,
                    **compare(actual, expected),
                }
            )
        except Exception as exc:
            # Avoid logging response bodies, images, credentials or contract text.
            report["cases"].append(
                {"case": folder.name, "error": getattr(exc, "code", type(exc).__name__)}
            )
    if not report["cases"]:
        raise SystemExit("No evaluation cases found")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if any("error" in result for result in report["cases"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
