"""Chatbot theo hợp đồng: chỉ trả lời câu đã qua kiểm tra nguồn và con số (ADR 0004)."""

import pytest

from app.contracts.extraction import ExtractionResult
from app.contracts.session_api import DevAnalyzeRequest
from app.modules.chat.service import run
from app.platform.llm.fake import FakeLLM

CASE = "case02_deduction"


@pytest.fixture(scope="module")
def analyzed(pipeline_fixture):
    result = pipeline_fixture.dev_analyze(DevAnalyzeRequest(case_id=CASE))
    extraction = ExtractionResult.model_validate(
        pipeline_fixture.catalog.require(CASE, "extraction.json")
    )
    return result, extraction


def ask(analyzed, kb, responses, question="Phí hồ sơ là bao nhiêu?", clauses=None):
    result, extraction = analyzed
    llm = FakeLLM({"ChatRawAnswer": responses})
    answer = run(
        question,
        [],
        result.report,
        None,
        clauses if clauses is not None else extraction.clauses,
        kb,
        llm,
    )
    return answer, llm


def sequence(*items):
    """Responder trả lần lượt từng response (lần gọi thứ hai dùng phần tử thứ hai)."""
    calls = iter(items)
    return lambda prompt, images: next(calls)


def test_grounded_answer_with_clause_citation(analyzed, kb):
    (text, citations, outcome), llm = ask(
        analyzed,
        kb,
        {"answer": "Phí hồ sơ là 2.000.000đ, trừ ngay khi giải ngân.", "clause_ids": ["c3"]},
    )
    assert outcome == "answered"
    assert text.startswith("Phí hồ sơ là 2.000.000đ")
    (citation,) = citations
    assert citation.kind == "clause" and citation.ref == "c3" and citation.page == 1
    assert "Phí hồ sơ 2.000.000đ" in citation.text
    assert len(llm.calls) == 1


def test_invented_clause_is_retried_then_guarded(analyzed, kb):
    bad = {"answer": "Điều khoản phạt rất nặng.", "clause_ids": ["c99"]}
    (text, citations, outcome), llm = ask(analyzed, kb, bad)
    assert outcome == "guarded" and citations == []
    assert text == kb.templates.chat.guarded
    assert len(llm.calls) == 2 and "c99" in llm.calls[1]["feedback"]


def test_invented_number_is_rejected_but_retry_can_fix(analyzed, kb):
    responses = sequence(
        {"answer": "Bạn sẽ trả tổng cộng 99.999.999đ."},
        {"answer": "Phí hồ sơ là 2.000.000đ.", "clause_ids": ["c3"]},
    )
    (text, _, outcome), llm = ask(analyzed, kb, responses)
    assert outcome == "answered" and "2.000.000" in text
    assert "99999999" in llm.calls[1]["feedback"]


def test_number_from_question_may_be_repeated(analyzed, kb):
    (text, _, outcome), _ = ask(
        analyzed,
        kb,
        {"answer": "Hợp đồng không nhắc tới khoản 777.000đ bạn hỏi."},
        question="Có khoản phí 777.000đ không?",
    )
    assert outcome == "answered" and "777.000" in text


def test_out_of_scope_uses_fixed_refusal(analyzed, kb):
    (text, citations, outcome), _ = ask(
        analyzed, kb, {"answer": "", "out_of_scope": True}, question="Cách kiện bên cho vay?"
    )
    assert outcome == "out_of_scope" and citations == []
    assert text == kb.templates.chat.out_of_scope


def test_legal_citation_must_come_from_report(analyzed, kb):
    result, _ = analyzed
    cited = {c.chunk_id for f in result.report.findings for c in f.citations}
    outside = next(cid for cid in kb.chunks if cid not in cited)
    (_, _, outcome), _ = ask(analyzed, kb, {"answer": "Theo luật.", "chunk_ids": [outside]})
    assert outcome == "guarded"
    if cited:
        chunk = sorted(cited)[0]
        (text, citations, outcome), _ = ask(
            analyzed, kb, {"answer": "Báo cáo dựa vào căn cứ này.", "chunk_ids": [chunk]}
        )
        assert outcome == "answered" and citations[0].kind == "legal"
        assert text.endswith(kb.templates.chat.not_legal_advice)


def test_glossary_answer(analyzed, kb):
    key = next(iter(kb.glossary))
    (_, citations, outcome), _ = ask(
        analyzed, kb, {"answer": "Đây là nghĩa của thuật ngữ.", "glossary_keys": [key]}
    )
    assert outcome == "answered" and citations[0].kind == "glossary"
    assert citations[0].text == kb.glossary[key].meaning


def test_personal_data_is_masked_before_sending(analyzed, kb):
    _, extraction = analyzed
    leaked = extraction.clauses[0].model_copy(
        update={"text": "Bên vay CCCD 012345678901, SĐT 0912345678."}
    )
    (_, citations, _), llm = ask(
        analyzed,
        kb,
        {"answer": "Đây là thông tin bên vay.", "clause_ids": [leaked.id]},
        clauses=[leaked, *extraction.clauses[1:]],
    )
    prompt = llm.calls[0]["prompt"]
    assert "012345678901" not in prompt and "0912345678" not in prompt
    assert "012345678901" not in citations[0].text


def test_invalid_schema_falls_back_to_guarded(analyzed, kb):
    (_, _, outcome), llm = ask(analyzed, kb, {"answer": "x", "unexpected": 1})
    assert outcome == "guarded" and len(llm.calls) == 2
