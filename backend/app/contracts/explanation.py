"""Intake XAI views. Evidence location is not semantic or legal verification.

This metadata never participates in loan calculations or the business input hash.
Values are serialized JSON strings so frozen audit records cannot be mutated in place.
"""

from typing import Literal

from pydantic import Field

from app.contracts.base import FrozenContractModel
from app.contracts.common import Evidence


class SourceReference(FrozenContractModel):
    extraction_id: str
    evidence: Evidence
    location_checked: bool
    context_only: bool = True
    reading_method: str | None = None
    reader_model: str | None = None
    image_sha256: str | None = None
    """Matching a quote does not prove each component value or a legal conclusion."""


class FieldExplanation(FrozenContractModel):
    path: str
    extraction_id: str
    original_value_json: str
    current_value_json: str
    source: Literal["extracted", "user_edited", "derived"]
    changed_from_extraction: bool
    source_text: str | None = None
    sources: tuple[SourceReference, ...] = ()
    component_paths: tuple[str, ...] = ()
    """Components share field context until individually verified; never infer more quotes."""
    reason_codes: tuple[str, ...] = ()
    dependency_paths: tuple[str, ...] = ()
    confirmed_version: int | None = None


class ConfirmationChange(FrozenContractModel):
    version: int = Field(ge=1)
    path: str
    before_json: str
    after_json: str
    source: str


class IntakeExplanation(FrozenContractModel):
    explanation_version: Literal["intake-v1"] = "intake-v1"
    extraction_id: str
    confirmed_version: int = Field(ge=1)
    confirmed_hash: str
    classification_hash: str
    fields: tuple[FieldExplanation, ...] = ()
    changes: tuple[ConfirmationChange, ...] = ()
    dispositions_json: str = "{}"
    history_truncated: bool = False
    history_complete: bool = True
    """False when resuming a pre-XAI confirmation without reconstructable history."""
