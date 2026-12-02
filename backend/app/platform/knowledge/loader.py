"""Nạp knowledge/ lúc khởi động và kiểm tra chéo (Kien_truc §3). Sai thì app không khởi động."""

import json
import unicodedata
from pathlib import Path
from typing import get_args

import yaml

from app.contracts.enums import FindingType, KnownAssumption, RuleSet
from app.contracts.intake import IntakeKnowledge
from app.contracts.review import ObservationKind

from .models import (
    AssumptionTemplate,
    ChatTemplates,
    DisplayRules,
    FindingTemplate,
    GlossaryTerm,
    GuardConfig,
    KnowledgeBase,
    LegalChunk,
    ReportLabels,
    Rules,
    Templates,
    Trap,
    VerdictTemplates,
)

# Mã rule_engine bắt buộc có trong rules.yaml (rule_engine tra theo id).
REQUIRED_RULES = (
    "R-RATE-CAP",
    "R-CRIMINAL-MULT",
    "R-LATE-INTEREST",
    "R-BREACH-PENALTY",
    "R-PREPAYMENT",
    "R-PRINCIPAL-GAP",
    "R-DATA-MISSING",
)


class KnowledgeError(RuntimeError):
    """knowledge/ sai định dạng hoặc thiếu tham chiếu."""


def _yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _norm(term: str) -> str:
    return unicodedata.normalize("NFC", term).strip().casefold()


def _glossary(path: Path) -> dict[str, GlossaryTerm]:
    """`key: {term, meaning, example}`. `term` là tên tiếng Việt hiển thị cho người dùng."""
    out = {}
    for key, value in (_yaml(path) or {}).items():
        if not isinstance(value, dict) or not value.get("term"):
            # Dạng cũ `key: câu` lấy khóa kỹ thuật làm tên thuật ngữ → lộ "deduction" trên UI.
            raise KnowledgeError(f"{path.name}/{key}: thiếu `term` tiếng Việt")
        out[key] = GlossaryTerm(**value)
    return out


def load_knowledge(root: Path) -> KnowledgeBase:
    root = Path(root)
    try:
        kb = _load(root)
    except KnowledgeError:
        raise
    except Exception as exc:  # file thiếu, YAML/JSON sai, schema sai
        raise KnowledgeError(f"Không nạp được knowledge/: {exc}") from exc
    _cross_check(kb)
    return kb


def _load(root: Path) -> KnowledgeBase:
    product = _yaml(root / "product_rules.yaml")
    intake = IntakeKnowledge(
        required_for_calculation=product["required_for_calculation"],
        review_fields=product.get("review_fields", []),
        signal_keywords=_yaml(root / "scope.yaml")["signal_keywords"],
        money_units=_yaml(root / "lexicon/money_units.yaml")["units"],
        money_labels=_yaml(root / "lexicon/money_labels.yaml") or {},
        pii_patterns=_yaml(root / "lexicon/pii_patterns.yaml")["patterns"],
        templates=_yaml(root / "templates/extraction.vi.yaml"),
    )
    traps_raw = json.loads((root / "traps.json").read_text(encoding="utf-8"))
    traps = [Trap(**t) for t in traps_raw["traps"]]
    chunks = [
        LegalChunk(**json.loads(line))
        for line in (root / "legal_chunks.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    for name, items, key in (("traps", traps, "code"), ("legal_chunks", chunks, "chunk_id")):
        ids = [getattr(x, key) for x in items]
        if len(ids) != len(set(ids)):
            raise KnowledgeError(f"Mã trùng trong {name}")

    confirm_glossary = _glossary(root / "glossary/confirm.vi.yaml")
    legal_glossary = _glossary(root / "glossary/legal.vi.yaml")
    dup_keys = set(confirm_glossary) & set(legal_glossary)
    dup_terms = {_norm(t.term) for t in confirm_glossary.values()} & {
        _norm(t.term) for t in legal_glossary.values()
    }
    if dup_keys or dup_terms:
        raise KnowledgeError(f"Thuật ngữ trùng giữa hai glossary: {dup_keys | dup_terms}")

    findings = {
        k: FindingTemplate(**v) for k, v in _yaml(root / "templates/findings.vi.yaml").items()
    }
    assumptions = {
        k: AssumptionTemplate(**v) for k, v in _yaml(root / "templates/assumptions.vi.yaml").items()
    }
    return KnowledgeBase(
        intake=intake,
        review_sources=_yaml(root / "review_sources.yaml")
        if (root / "review_sources.yaml").exists()
        else {},
        rules=Rules(**_yaml(root / "rules.yaml")),
        traps={t.code: t for t in traps},
        chunks={c.chunk_id: c for c in chunks},
        templates=Templates(
            findings=findings,
            verdicts=VerdictTemplates(**_yaml(root / "templates/verdicts.vi.yaml")),
            assumptions=assumptions,
            report=ReportLabels(**_yaml(root / "templates/report.vi.yaml")),
            chat=ChatTemplates(**_yaml(root / "templates/chat.vi.yaml")),
        ),
        guard=GuardConfig(**_yaml(root / "templates/guard.yaml")),
        display=DisplayRules(**(product.get("display") or {})),
        glossary={**confirm_glossary, **legal_glossary},
    )


def _cross_check(kb: KnowledgeBase) -> None:
    errors: list[str] = []
    chunk_ids = set(kb.chunks)

    for name in RuleSet:
        if name.value not in kb.rules.rule_sets:
            errors.append(f"rules.yaml thiếu rule_set {name.value}")
    for name, rule_set in kb.rules.rule_sets.items():
        ids = [r.id for r in rule_set.rules]
        if len(ids) != len(set(ids)):
            errors.append(f"rule id trùng trong {name}")
        for rid in REQUIRED_RULES:
            if rid not in ids:
                errors.append(f"rules.yaml/{name} thiếu {rid}")
        for rule in rule_set.rules:
            errors += [
                f"{rule.id}: chunk_id {c} không có trong legal_chunks.jsonl"
                for c in rule.source_chunk_ids
                if c not in chunk_ids
            ]
            if rule.verified and not (
                rule.verified_by and rule.verified_role and rule.verified_date
            ):
                errors.append(f"{rule.id}: verified=true cần verified_by/role/date (ADR 0002)")
            if rule.max_type_unverified is FindingType.LEGAL_RISK:
                errors.append(f"{rule.id}: chưa verified không được phát legal_risk")
            if (
                rule.outputs
                and rule.id not in kb.templates.findings
                and not any(k.startswith(rule.id + ".") for k in kb.templates.findings)
            ):
                errors.append(f"{rule.id}: thiếu template trong findings.vi.yaml")

    for trap in kb.traps.values():
        errors += [
            f"{trap.code}: chunk_id {c} không có trong legal_chunks.jsonl"
            for c in trap.legal_chunk_ids
            if c not in chunk_ids
        ]
        if trap.code not in kb.templates.findings:
            errors.append(f"{trap.code}: thiếu template trong findings.vi.yaml")

    for code in vars(KnownAssumption):
        if not code.startswith("_") and code not in kb.templates.assumptions:
            errors.append(f"AssumptionCode {code}: thiếu câu trong assumptions.vi.yaml")

    for key, template in kb.templates.findings.items():
        errors += [
            f"findings.vi.yaml/{key}: glossary '{g}' không tồn tại"
            for g in template.glossary
            if g not in kb.glossary
        ]

    for code in (
        "NEEDS_USER_INPUT",
        "REVIEW_FIELD",
        "WORDS_DIGITS_MISMATCH",
        "RECEIVED_DIFFERS",
        "RECEIVED_GAP_UNEXPLAINED",
    ):
        if code not in kb.intake.templates:
            errors.append(f"extraction.vi.yaml thiếu {code}")

    for kind in get_args(ObservationKind):
        code = "OBS_" + kind.upper()
        if not kb.intake.templates.get(code):
            errors.append(f"extraction.vi.yaml thiếu {code}")

    if errors:
        raise KnowledgeError("knowledge/ không hợp lệ:\n- " + "\n- ".join(errors))
