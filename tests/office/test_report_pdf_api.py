"""Office 보고서 PDF 내려받기: Markdown은 저장만 하고 화면에는 PDF를 준다(Chrome 인쇄는 가짜로 대신한다)."""
from pathlib import Path

from fastapi.testclient import TestClient

from fin_research import report_pdf
from sai_research_office.api import create_app
from sai_research_office.models import OfficeRequest, OfficeRun
from sai_research_office.store import RunStore


def make_client(tmp_path, status="completed", report="# 테스트 기업 보고서\n\n본문"):
    client = TestClient(create_app(root=tmp_path / "office"))
    run = OfficeRun(request=OfficeRequest(request="PDF 확인", targets=[{
        "company": "테스트 기업", "corp_code": "12345678", "fiscal_year": 2025,
        "scope": "consolidated", "rcept_no": "20260101000000"}]), run_id="pdf-run", status=status, report=report)
    # 앱이 만들어진 뒤(시작 복구가 끝난 뒤) 저장소에 실행을 넣는다.
    RunStore(tmp_path / "office").create(run)
    return client


def fake_pdf(calls):
    def write(markdown, pdf_path, title="", **_):
        calls.append((markdown, Path(pdf_path), title))
        Path(pdf_path).parent.mkdir(parents=True, exist_ok=True)
        Path(pdf_path).write_bytes(b"%PDF-1.7 fake")
        return Path(pdf_path)
    return write


def test_final_report_downloads_as_pdf_and_keeps_markdown_text(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(report_pdf, "markdown_to_pdf", fake_pdf(calls))
    client = make_client(tmp_path)
    response = client.get("/api/office/runs/pdf-run/report.pdf?final=true")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert 'filename="office_pdf-run_final.pdf"' in response.headers["content-disposition"]
    markdown, path, title = calls[0]
    assert markdown.startswith("# 테스트 기업 보고서")
    assert path == tmp_path / "office" / "pdf-run" / "report.pdf" and path.is_file()
    assert title == "테스트 기업 재무 분석 보고서"


def test_draft_pdf_uses_revision_name_and_final_waits_for_approval(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(report_pdf, "markdown_to_pdf", fake_pdf(calls))
    client = make_client(tmp_path, status="awaiting_final_approval")
    assert client.get("/api/office/runs/pdf-run/report.pdf?final=true").status_code == 409
    response = client.get("/api/office/runs/pdf-run/report.pdf")
    assert response.status_code == 200
    assert calls[-1][1].name == "draft_r1.pdf"


def test_missing_report_or_chrome_failure_is_reported(tmp_path, monkeypatch):
    def fail(*_args, **_kwargs):
        raise report_pdf.PdfExportError("Chrome을 찾지 못했습니다.")
    monkeypatch.setattr(report_pdf, "markdown_to_pdf", fail)
    assert make_client(tmp_path / "empty", report="").get("/api/office/runs/pdf-run/report.pdf").status_code == 409
    response = make_client(tmp_path / "chrome").get("/api/office/runs/pdf-run/report.pdf?final=true")
    assert response.status_code == 503
    assert "Chrome" in response.json()["detail"]
