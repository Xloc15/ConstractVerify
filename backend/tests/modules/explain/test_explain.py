from app.contracts.session_api import DevAnalyzeRequest


def test_citations_and_glossary_are_built_by_code(pipeline_fixture, kb):
    report = pipeline_fixture.dev_analyze(DevAnalyzeRequest(case_id="case02_deduction")).report
    rate = report.findings[0]
    assert rate.title == "Dấu hiệu cho vay lãi nặng"
    assert {c.chunk_id for c in rate.citations} == {"blhs2015-d201", "nq01-2021-hdtp"}
    assert rate.citations[0].label == kb.chunks[rate.citations[0].chunk_id].label
    assert "lãi thực" in report.glossary[0].term.lower()
    assert rate.calc_text and "92 ngày" in rate.calc_text


def test_missing_fields_are_human_labels(pipeline_fixture):
    report = pipeline_fixture.dev_analyze(DevAnalyzeRequest(case_id="case04_missing")).report
    assert report.findings[0].impact == "Còn thiếu: ngày nhận tiền."


def test_every_template_renders_for_every_mock_case(pipeline_fixture):
    for case in pipeline_fixture.catalog.cases():
        report = pipeline_fixture.dev_analyze(DevAnalyzeRequest(case_id=case)).report
        texts = [report.headline] + [f.title + f.impact + f.explanation for f in report.findings]
        assert all("{" not in t for t in texts), case
