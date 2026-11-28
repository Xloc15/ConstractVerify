"""Retriever MVP: lọc metadata trước, rồi đưa hết các đoạn còn lại vào context (Rule.md §6.2)."""

from app.contracts.classification import Classification
from app.platform.knowledge.models import KnowledgeBase, LegalChunk, Trap


def traps_for(classification: Classification, kb: KnowledgeBase) -> list[Trap]:
    return [t for t in kb.traps.values() if classification.lender_kind in t.applies_to]


def chunks_for(classification: Classification, traps: list[Trap], kb: KnowledgeBase):
    """Đoạn luật có `pham_vi` chứa rule_set VÀ chung chủ đề với ít nhất một bẫy được xét."""
    topics = {topic for trap in traps for topic in trap.chu_de}
    rule_set = classification.rule_set.value if classification.rule_set else None
    selected: list[LegalChunk] = [
        c for c in kb.chunks.values() if rule_set in c.pham_vi and topics.intersection(c.chu_de)
    ]
    return sorted(selected, key=lambda c: c.chunk_id)
