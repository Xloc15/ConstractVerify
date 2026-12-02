import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.contracts.errors import AppError
from app.platform.knowledge.loader import KnowledgeError, load_knowledge
from app.platform.llm.replay import RecordingLLM, ReplayLLM
from app.platform.observability.logging import mask
from app.platform.storage.sessions import SessionStore

KNOWLEDGE = Path(__file__).resolve().parents[3] / "knowledge"


@pytest.fixture
def knowledge_copy(tmp_path):
    target = tmp_path / "knowledge"
    shutil.copytree(KNOWLEDGE, target)
    return target


def test_duplicate_glossary_term_blocks_startup(knowledge_copy):
    path = knowledge_copy / "glossary/legal.vi.yaml"
    path.write_text(path.read_text("utf-8") + "\nderived:\n  term: x\n  meaning: y\n", "utf-8")
    with pytest.raises(KnowledgeError, match="trùng"):
        load_knowledge(knowledge_copy)


def test_glossary_terms_are_vietnamese_not_technical_keys(knowledge_copy):
    """Chatbot/báo cáo hiển thị `term`: không được là khóa kỹ thuật (từng lộ "deduction")."""
    kb = load_knowledge(knowledge_copy)
    assert all(term.term != key for key, term in kb.glossary.items())
    path = knowledge_copy / "glossary/confirm.vi.yaml"
    path.write_text(path.read_text("utf-8") + "\nfee: Một khoản phí.\n", "utf-8")
    with pytest.raises(KnowledgeError, match="term"):
        load_knowledge(knowledge_copy)


def test_missing_chunk_reference_blocks_startup(knowledge_copy):
    path = knowledge_copy / "traps.json"
    path.write_text(path.read_text("utf-8").replace('"blds2015-d463"', '"khong-co"'), "utf-8")
    with pytest.raises(KnowledgeError, match="khong-co"):
        load_knowledge(knowledge_copy)


def test_missing_trap_template_blocks_startup(knowledge_copy):
    path = knowledge_copy / "templates/findings.vi.yaml"
    path.write_text(path.read_text("utf-8").replace("\nT13:", "\nT13_OLD:"), "utf-8")
    with pytest.raises(KnowledgeError, match="T13"):
        load_knowledge(knowledge_copy)


def test_verified_without_reviewer_blocks_startup(knowledge_copy):
    path = knowledge_copy / "rules.yaml"
    text = path.read_text("utf-8").replace("        verified: false", "        verified: true", 1)
    path.write_text(text, "utf-8")
    with pytest.raises(KnowledgeError, match="ADR 0002"):
        load_knowledge(knowledge_copy)


def test_all_rules_unverified_in_repo(kb):
    rules = kb.rule_set("civil_loan").rules
    assert all(not r.verified for r in rules)
    # Chưa đoạn luật nào được người có chuyên môn xác nhận (ADR 0002). Đoạn thuê nhà là nguyên
    # văn (ADR 0005) và phải dẫn về văn bản chính thức.
    assert all(not c.verified for c in kb.chunks.values())
    assert {c.text_kind for c in kb.chunks.values()} <= {"summary_unverified", "verbatim"}
    assert all(
        "chinhphu.vn" in c.url_nguon for c in kb.chunks.values() if c.text_kind == "verbatim"
    )


def test_session_ttl_and_delete(tmp_path):
    now = [datetime(2026, 1, 1, tzinfo=UTC)]
    store = SessionStore(tmp_path / "s", ttl_min=30, clock=lambda: now[0])
    a = store.create()
    (a.directory / "upload.jpg").write_bytes(b"x")
    now[0] += timedelta(minutes=31)
    with pytest.raises(AppError, match="SESSION_EXPIRED"):
        store.get(a.id)
    assert not a.directory.exists()
    b = store.create()
    store.delete(b.id)
    with pytest.raises(AppError, match="SESSION_NOT_FOUND"):
        store.get(b.id)


def test_store_preserves_unowned_directories(tmp_path):
    (tmp_path / "s/old").mkdir(parents=True)
    SessionStore(tmp_path / "s", 30)
    assert (tmp_path / "s/old").exists()


def test_store_purges_stale_instance_directories(tmp_path):
    import os
    import time

    stale = tmp_path / "s/instance-old"
    fresh = tmp_path / "s/instance-live"
    for d in (stale, fresh):
        (d / "sess").mkdir(parents=True)
    old = time.time() - 31 * 60
    os.utime(stale, (old, old))
    store = SessionStore(tmp_path / "s", 30)
    assert not stale.exists()
    assert fresh.exists()
    store.close()
    assert not store.root.exists()
    assert fresh.exists()


def test_replay_roundtrip(tmp_path):
    from app.modules.explain.service import HeadlineOutput
    from app.platform.llm.fake import FakeLLM

    inner = FakeLLM({"HeadlineOutput": {"headline": "ok"}})
    RecordingLLM(inner, tmp_path, synthetic_only=True).complete(
        prompt="p", response_model=HeadlineOutput
    )
    replay = ReplayLLM(tmp_path)
    assert replay.complete(prompt="p", response_model=HeadlineOutput).headline == "ok"
    with pytest.raises(AppError, match="LLM_REPLAY_MISS"):
        replay.complete(prompt="khác", response_model=HeadlineOutput)


def test_log_masks_pii():
    assert mask("CCCD 012345678901, SĐT 0912345678") == "CCCD [CCCD], SĐT [SĐT]"


def test_app_env_defaults_to_prod(monkeypatch):
    """V12: quên đặt APP_ENV thì không bật /api/dev/*."""
    from app.config import Settings

    monkeypatch.delenv("APP_ENV", raising=False)
    assert Settings().app_env == "prod"
