import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from app.contracts.extraction import ExtractionResult
from app.contracts.intake import IntakeKnowledge

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def kb():
    def read(relative):
        return yaml.safe_load((ROOT / "knowledge" / relative).read_text(encoding="utf-8"))

    return SimpleNamespace(
        intake=IntakeKnowledge(
            **read("product_rules.yaml"),
            signal_keywords=read("scope.yaml")["signal_keywords"],
            money_units=read("lexicon/money_units.yaml")["units"],
            pii_patterns=read("lexicon/pii_patterns.yaml")["patterns"],
            templates=read("templates/extraction.vi.yaml"),
        )
    )


@pytest.fixture
def extracted():
    path = Path(__file__).parent / "fixtures/cases/case01_clean/extraction.json"
    return ExtractionResult.model_validate(json.loads(path.read_text(encoding="utf-8")))
