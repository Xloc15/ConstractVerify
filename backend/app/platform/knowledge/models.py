"""KnowledgeBase: dữ liệu nạp từ knowledge/ lúc khởi động (Lộc).

Module nhận `KnowledgeBase` qua tham số, không tự đọc file (Phan_cong §5.3).
Nạp và kiểm tra chéo: `platform/knowledge/loader.py::load_knowledge`.
"""

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.contracts.common import Rate
from app.contracts.enums import Action, FindingType, LenderKind, Severity
from app.contracts.intake import IntakeKnowledge
from app.contracts.review import ReviewSource


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# ── rules.yaml ──


class RuleDef(_Model):
    id: str
    kind: str
    """`legal` (căn cứ pháp lý) hoặc `product` (kiểm dữ liệu sản phẩm)."""
    title: str
    trigger: str
    outputs: list[FindingType]
    max_type_unverified: FindingType
    params: dict[str, Any] = {}
    source_chunk_ids: list[str] = []
    verified: bool = False
    verified_by: str | None = None
    verified_role: str | None = None
    verified_date: str | None = None
    review_evidence: str | None = None

    def param(self, name: str) -> Decimal:
        return Decimal(str(self.params[name]))


class RuleSetDef(_Model):
    metric: str
    legal_rate_formula: str
    day_count: str
    grey_zone_relative: Rate
    rules: list[RuleDef]

    def rule(self, rule_id: str) -> RuleDef:
        for rule in self.rules:
            if rule.id == rule_id:
                return rule
        raise KeyError(rule_id)


class Rules(_Model):
    version: str
    review_status: str
    rule_sets: dict[str, RuleSetDef]
    credit_institution: dict[str, Any] = {}


# ── traps.json ──


class Trap(_Model):
    code: str = Field(pattern=r"^T\d{2}$")
    name: str
    description: str
    detection_hint: str
    applies_to: list[LenderKind] = Field(min_length=1)
    max_type: FindingType
    rate_related: bool
    chu_de: list[str] = []
    legal_chunk_ids: list[str] = []
    severity: Severity
    action: Action
    rule_id: str | None = None


# ── legal_chunks.jsonl ──


class LegalChunk(_Model):
    chunk_id: str
    van_ban: str
    so_hieu: str
    dieu: str | None = None
    khoan: str | None = None
    tieu_de: str
    text: str
    text_kind: str
    """`summary_unverified` (tóm tắt, chưa xác minh) hoặc `verbatim` (nguyên văn)."""
    pham_vi: list[str]
    chu_de: list[str]
    url_nguon: str
    verified: bool = False

    @property
    def label(self) -> str:
        """ "BLDS 2015, Điều 468, khoản 1" — dùng cho Citation.label (code dựng)."""
        parts = [self.van_ban]
        if self.dieu:
            parts.append(f"Điều {self.dieu}")
        if self.khoan:
            parts.append(f"khoản {self.khoan}")
        return ", ".join(parts)


# ── templates/ ──


class FindingTemplate(_Model):
    title: str
    impact: str
    explanation: str
    calc: str | None = None
    questions: list[str] = []
    glossary: list[str] = []


class AssumptionTemplate(_Model):
    text: str
    question: str | None = None


class VerdictTemplates(_Model):
    headlines: dict[str, str]
    fallback_headlines: dict[str, str]
    disclaimer: str
    advisor_hint: str


class ReportLabels(_Model):
    cashflow_labels: dict[str, str]
    cost_reasons: dict[str, str]
    cost_labels: dict[str, str]
    field_labels: dict[str, str]
    trace_steps: dict[str, str] = {}
    """Finding.trace → câu "Xem cách đánh giá" (không chứa số)."""
    validation_errors: dict[str, str] = {}


class DisplayRules(_Model):
    """Quy tắc hiển thị (product_rules.yaml › display), Design.md D15. Không phải ngưỡng pháp lý."""

    show_multiple_min: Rate = Decimal("2")
    """`cap_multiple` ≥ ngưỡng này → `ReportNumbers.show_multiple = True`."""


class GuardConfig(_Model):
    forbidden_phrases: list[str]
    negation_words: list[str]


class GlossaryTerm(_Model):
    term: str
    meaning: str
    example: str | None = None


class ChatTemplates(_Model):
    """Câu cố định của chatbot (templates/chat.vi.yaml)."""

    out_of_scope: str
    guarded: str
    not_legal_advice: str
    clause_label: str


class Templates(_Model):
    findings: dict[str, FindingTemplate]
    verdicts: VerdictTemplates
    assumptions: dict[str, AssumptionTemplate]
    report: ReportLabels
    chat: ChatTemplates


# ── Tổng ──


# ── rental/rental.vi.yaml (ADR 0005, hợp đồng thuê nhà ở) ──


class RentalField(_Model):
    path: str = Field(pattern=r"^[a-z_]+$")
    label: str
    kind: str = Field(pattern=r"^(money|count|date|text)$")
    required: bool = False
    hint: str = ""


class RentalTrap(_Model):
    code: str = Field(pattern=r"^TR\d{2}$")
    name: str
    detection_hint: str
    chunk_ids: list[str] = Field(min_length=1)
    severity: Severity
    action: Action
    title: str
    impact: str
    explanation: str
    questions: list[str] = []


class RentalRule(_Model):
    chunk_ids: list[str] = Field(min_length=1)
    severity: Severity
    title: str
    impact: str
    explanation: str
    """Có thể chứa {months}, {threshold}, {tenant}, {landlord}: code điền số đã xác nhận."""
    questions: list[str] = []
    threshold_months: Decimal | None = None
    threshold_days: int | None = None


class RentalKnowledge(_Model):
    version: str
    review_status: str
    max_type_unverified: FindingType
    detection: dict[str, list[str]]
    fields: list[RentalField]
    traps: list[RentalTrap]
    rules: dict[str, RentalRule]
    headline: dict[str, str]
    disclaimer: str

    def field(self, path: str) -> RentalField:
        return next(f for f in self.fields if f.path == path)


class KnowledgeBase(_Model):
    """Toàn bộ tri thức. `intake` là phần Hưng dùng (contracts/intake.py)."""

    review_sources: dict[str, ReviewSource] = {}
    intake: IntakeKnowledge
    rules: Rules
    traps: dict[str, Trap]
    chunks: dict[str, LegalChunk]
    templates: Templates
    guard: GuardConfig
    display: DisplayRules = DisplayRules()
    glossary: dict[str, GlossaryTerm]
    """Gộp glossary/confirm.vi.yaml + legal.vi.yaml + rental.vi.yaml (khóa không trùng)."""
    rental: RentalKnowledge | None = None
    """Tri thức hợp đồng thuê nhà ở; None nếu thư mục knowledge/ không có rental/."""

    def rule_set(self, name: str) -> RuleSetDef:
        return self.rules.rule_sets[name]

    def finding_template(self, *keys: str | None) -> FindingTemplate:
        """Khóa đầu tiên có template thắng. Không có thì lỗi rõ ràng (không im lặng)."""
        for key in keys:
            if key and key in self.templates.findings:
                return self.templates.findings[key]
        raise KeyError(f"Thiếu template finding cho {keys}")
