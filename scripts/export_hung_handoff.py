"""Export tested handoff snapshots, not legal-analysis expected outputs.
Run after tests. Golden numerical assertions remain in tests/modules/confirm.
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import yaml  # noqa: E402
from app.contracts.extraction import ExtractionResult  # noqa: E402
from app.contracts.intake import IntakeKnowledge  # noqa: E402
from app.contracts.loan import ConfirmEdits, MoneyItemDecision  # noqa: E402
from app.modules.classify.service import run as classify  # noqa: E402
from app.modules.confirm.service import run as confirm  # noqa: E402
from app.contracts.errors import AppError  # noqa: E402


def main():
    def read(name):
        return yaml.safe_load((ROOT / "knowledge" / name).read_text(encoding="utf-8"))
    kb = SimpleNamespace(intake=IntakeKnowledge(**read("product_rules.yaml"),
        money_units=read("lexicon/money_units.yaml")["units"],
        signal_keywords=read("scope.yaml")["signal_keywords"],
        pii_patterns=read("lexicon/pii_patterns.yaml")["patterns"], templates=read("templates/extraction.vi.yaml")))
    for folder in sorted((ROOT / "backend/tests/fixtures/cases").iterdir()):
        if not folder.is_dir():
            continue
        extraction = ExtractionResult.model_validate_json((folder / "extraction.json").read_text(encoding="utf-8"))
        lender = "credit_institution" if folder.name == "case05_outside" else "individual"
        classification = classify(extraction, lender, kb)
        (folder / "classification.json").write_text(classification.model_dump_json(indent=2), encoding="utf-8")
        if classification.scope == "out_of_scope":
            continue
        decisions = [MoneyItemDecision(**{key: getattr(item, key) for key in MoneyItemDecision.model_fields}) for item in extraction.money_items]
        edits = ConfirmEdits(extraction_id=extraction.extraction_id, money_item_decisions=decisions)
        try:
            confirmed = confirm(extraction, classification, edits, None)
        except AppError as exc:
            if exc.code != "CONFIRM_DERIVED_REQUIRED":
                raise
            # This is an explicit authored test decision, not application auto-confirmation.
            edits.confirmed_derived = exc.detail["fields"]
            confirmed = confirm(extraction, classification, edits, None)
        (folder / "confirm_edits.json").write_text(edits.model_dump_json(indent=2), encoding="utf-8")
        (folder / "confirmed.json").write_text(confirmed.model_dump_json(indent=2), encoding="utf-8")
        (ROOT / "demo/cache" / f"{folder.name}.extraction.json").write_text(extraction.model_dump_json(indent=2), encoding="utf-8")
        print(json.dumps({"case": folder.name, "received": confirmed.amount_received.value,
                          "payments": len(confirmed.repayment_schedule.items), "unresolved": len(confirmed.unresolved)}))


if __name__ == "__main__":
    main()
