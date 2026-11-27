"""Hưng-owned port payloads. Lộc's loader supplies KnowledgeBase.intake."""

from typing import Protocol, TypeVar

from pydantic import BaseModel, Field

from app.contracts.base import ContractModel


class IntakeKnowledge(ContractModel):
    required_for_calculation: list[str]
    review_fields: list[str] = Field(default_factory=list)
    signal_keywords: dict[str, list[str]]
    money_units: list[str]
    money_labels: dict[str, list[str]] = Field(default_factory=dict)
    pii_patterns: dict[str, str]
    templates: dict[str, str]


ResponseT = TypeVar("ResponseT", bound=BaseModel)


class VisionClient(Protocol):
    model: str

    def complete(
        self,
        *,
        prompt: str,
        images: list[str],
        response_model: type[ResponseT],
        feedback: str | None = None,
    ) -> ResponseT: ...
