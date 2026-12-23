"""Тесты /documents/extract — проверка обратной совместимости."""
from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path: Path, monkeypatch) -> TestClient:
    """TestClient с изолированным storage."""
    from app.core.config import settings

    monkeypatch.setattr("app.services.docx_core.PROJECT_ROOT", tmp_path / "storage" / "projects")
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path / "storage"))
    monkeypatch.setattr(settings, "input_dir", str(tmp_path / "storage" / "inputs"))
    monkeypatch.setattr(settings, "output_dir", str(tmp_path / "storage" / "outputs"))
    monkeypatch.setattr(settings, "report_dir", str(tmp_path / "storage" / "reports"))

    # ensure_dirs создаст папки
    from app.core.config import ensure_dirs

    ensure_dirs()

    from app.main import create_app

    app = create_app()
    return TestClient(app)


def _docx_bytes(path: Path) -> bytes:
    return path.read_bytes()


def test_extract_returns_legacy_format(client: TestClient, with_table_docx: Path) -> None:
    files = {
        "file": (
            "with_table.docx",
            _docx_bytes(with_table_docx),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    }
    response = client.post("/documents/extract", files=files)

    assert response.status_code == 200
    body = response.json()

    assert "project_id" in body
    assert "paragraphs" in body
    assert "tables" in body
    assert "images" in body

    assert len(body["tables"]) == 1
    assert body["tables"][0]["id"] == "table_1"
    assert body["tables"][0]["rows"][0][0] == "Заголовок 1"


def test_extract_saves_parsed_json(client: TestClient, with_table_docx: Path) -> None:
    files = {
        "file": (
            "with_table.docx",
            _docx_bytes(with_table_docx),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    }
    response = client.post("/documents/extract", files=files)
    assert response.status_code == 200

    project_id = response.json()["project_id"]

    from app.core.config import settings

    project_dir = Path(settings.storage_dir) / "projects" / project_id

    assert (project_dir / "parsed.json").exists()
    assert (project_dir / "extract_response.json").exists()


def test_extract_rejects_non_docx(client: TestClient) -> None:
    files = {"file": ("notes.txt", b"text", "text/plain")}
    response = client.post("/documents/extract", files=files)

    assert response.status_code == 400


def test_extract_respects_provided_project_id(
    client: TestClient, simple_docx: Path
) -> None:
    files = {
        "file": (
            "simple.docx",
            _docx_bytes(simple_docx),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    }
    response = client.post(
        "/documents/extract",
        files=files,
        data={"project_id": "my-project-123"},
    )

    assert response.status_code == 200
    assert response.json()["project_id"] == "my-project-123"


def test_extract_generates_project_id_when_missing(
    client: TestClient, simple_docx: Path
) -> None:
    files = {
        "file": (
            "simple.docx",
            _docx_bytes(simple_docx),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    }
    response = client.post("/documents/extract", files=files)
    assert response.status_code == 200
    project_id = response.json()["project_id"]

    assert project_id
    assert len(project_id) == 32  # uuid4().hex


def test_extract_images_have_paths(
    client: TestClient, with_images_docx: Path
) -> None:
    files = {
        "file": (
            "with_images.docx",
            _docx_bytes(with_images_docx),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    }
    response = client.post("/documents/extract", files=files)
    assert response.status_code == 200

    images = response.json()["images"]
    assert len(images) == 2
    for img in images:
        assert img["path"]
        assert Path(img["path"]).exists()


def test_upload_keeps_original_objects_and_ignores_ai_replacements(client):
    from base64 import b64encode
    from docx import Document
    from docx.oxml import OxmlElement
    from PIL import Image

    picture = io.BytesIO()
    Image.new('RGB', (40, 20), 'blue').save(picture, 'PNG')
    doc = Document()
    doc.add_paragraph('Аннотация до введения')
    doc.add_heading('Введение', level=1)
    doc.add_paragraph('Исходные данные').add_run(' сохранены').bold = True
    doc.add_table(rows=1, cols=1).cell(0, 0).text = '42 мс'
    p = doc.add_paragraph()
    p.add_run().add_picture(picture)
    p.add_run().add_picture(picture)
    doc.add_paragraph()._p.append(OxmlElement('m:oMath'))
    source = io.BytesIO()
    doc.save(source)
    result = client.post('/documents/extract', files={'file': ('work.docx', source.getvalue())})
    assert result.status_code == 200
    assert len(result.json()['images']) == 2
    result = client.post('/documents/apply_ml_changes', json={
        'project_id': result.json()['project_id'],
        'title_page': {'lab_title': 'Заголовок', 'faculty': 'Факультет'},
        'ml_response': {'generated_sections': [{'section': 'introduction', 'text': 'Подмена'}],
                        'bibliography': ['Вымышленный источник']},
        'uploaded_images': [{'data_base64': b64encode(picture.getvalue()).decode(), 'caption': 'Схема'}],
    })
    assert result.status_code == 200
    output = Document(io.BytesIO(result.content))
    text = [p.text for p in output.paragraphs]
    assert 'Факультет' in text and 'Аннотация до введения' in text
    assert text.count('Исходные данные сохранены') == 1
    assert 'Подмена' not in text and 'Вымышленный источник' not in str(text)
    assert len(output.inline_shapes) == 3 and text[-1] == 'Рисунок 3 — Схема'
    assert output.tables[0].cell(0, 0).text == '42 мс'
    assert output.element.body.xpath('.//m:oMath')


def test_malformed_docx(client):
    result = client.post('/documents/extract', files={'file': ('broken.docx', b'not a docx')})
    assert result.status_code == 422


def test_failed_pdf_conversion_does_not_reuse_old_file(monkeypatch, tmp_path):
    from app.services import document_assembler as assembler
    from types import SimpleNamespace
    source = tmp_path / 'old.docx'
    cached = tmp_path / 'old.pdf'
    cached.write_bytes(b'%PDF-1.4\n%%EOF')
    monkeypatch.setattr(assembler, '_office', lambda: 'soffice')

    def failed(command, **kwargs):
        assert any(arg.startswith('-env:UserInstallation=file:') for arg in command)
        return SimpleNamespace(returncode=1)

    monkeypatch.setattr(assembler.subprocess, 'run', failed)
    assert not assembler.convert_docx_to_pdf(str(source), str(cached))
