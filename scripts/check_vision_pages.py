"""Offline configuration check; --live sends one synthetic image per provider (may cost quota)."""

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import _dotenv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    _dotenv.load()
    from app.config import Settings
    from app.contracts.errors import AppError
    from app.platform.llm.providers.build import build_client, parse_chain
    from httpx import HTTPError
    from openai import OpenAIError
    from pydantic import BaseModel, ValidationError

    class Probe(BaseModel):
        code: str

    settings = Settings()
    entries = parse_chain("vision", settings.vision_llm, settings.llm_env)
    allowed = {x.strip() for x in settings.vision_image_models.split(",")}
    if not entries:
        print("VISION_LLM is empty.")
        return 1
    for entry in entries:
        print(
            f"{entry.label}: key={'present' if entry.api_key else 'missing'}; image declaration={entry.label in allowed}"
        )
    if not args.live:
        print(
            "No API request made. Image support and extraction quality are NOT verified."
        )
        print(
            "Use --live for a small synthetic image probe; configure successful labels in VISION_IMAGE_MODELS."
        )
        return int(any(e.missing() for e in entries))
    from PIL import Image, ImageDraw

    passed = []
    with tempfile.TemporaryDirectory(prefix="vision-probe-") as directory:
        path = Path(directory) / "probe.jpg"
        image = Image.new("RGB", (800, 200), "white")
        ImageDraw.Draw(image).text(
            (30, 60), "CODE: CV-4827", fill="black", font_size=48
        )
        image.save(path)
        for entry in entries:
            try:
                client = build_client(entry, timeout=60, max_retries=0)
                result = client.complete(
                    prompt="Read CODE in the image. Return JSON with code only.",
                    images=[str(path)],
                    response_model=Probe,
                )
                if result.code != "CV-4827":
                    print(f"{entry.label}: image content did not match.")
                    continue
                passed.append(entry.label)
                print(
                    f"{entry.label}: synthetic image + JSON probe passed; contract quality not tested."
                )
            except (AppError, OpenAIError, HTTPError, ValidationError, ValueError, OSError) as exc:
                print(
                    f"{entry.label}: failed ({type(exc).__name__}); check endpoint, image support and quota."
                )
    print("Successful image probe labels: " + ",".join(passed))
    return int(len(passed) != len(entries))


if __name__ == "__main__":
    raise SystemExit(main())
