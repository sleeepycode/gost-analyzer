from base64 import b64encode
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import quote
from uuid import uuid4

import httpx
from fastapi import HTTPException, Response

from app.schemas.project import DocumentDraft, ProjectExportRequest
from app.services import doc_service_client
from app.services.storage import ALLOWED_PROJECT_IMAGE_EXTENSIONS, get_project_root


MEDIA_TYPES = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}
# Doc Service limits each Base64 string to 16,000,000 characters.
MAX_IMAGE_BYTES = 12_000_000


def _image_ids(draft: DocumentDraft):
    rich = draft.settings.get("richSections", {})
    if not isinstance(rich, dict):
        raise HTTPException(422, "Некорректная структура разделов.")
    for section in draft.sections:
        if section.id not in rich:
            for block in section.blocks:
                if block.type == "image":
                    yield block.image_id
            continue
        pending = [rich[section.id]]
        while pending:
            node = pending.pop()
            if not isinstance(node, dict) or not isinstance(node.get("content", []), list):
                raise HTTPException(422, "Некорректное содержимое раздела.")
            if node.get("type") == "figureBlock":
                attrs = node.get("attrs")
                yield attrs.get("imageId") if isinstance(attrs, dict) else None
            pending.extend(node.get("content", []))


def _images(draft: DocumentDraft) -> list[dict]:
    root = get_project_root(draft.project_id).resolve()
    folder = root / "images"
    indexed = {}
    for item in draft.images:
        key = item.get("image_id") or item.get("id")
        if isinstance(key, str):
            indexed[key] = item
    result = {}
    for key in _image_ids(draft):
        if not isinstance(key, str) or not key or key not in indexed:
            raise HTTPException(422, "В черновике нет данных для одного из рисунков.")
        if key in result:
            continue
        item = indexed[key]
        name = item.get("filename")
        if not name and isinstance(item.get("path"), str):
            name = Path(item["path"].replace("\\", "/")).name
        if (not isinstance(name, str) or re.search(r'[\\/:\x00-\x1f]', name)
                or Path(name).suffix.lower() not in ALLOWED_PROJECT_IMAGE_EXTENSIONS):
            raise HTTPException(422, "Некорректное имя изображения.")
        try:
            path = (folder / name).resolve(strict=True)
            if path.parent != folder or not path.is_file():
                raise HTTPException(422, "Изображение недоступно в проекте.")
            with path.open("rb") as source:
                data = source.read(MAX_IMAGE_BYTES + 1)
        except (OSError, RuntimeError) as exc:
            raise HTTPException(422, "Изображение проекта недоступно. Загрузите его повторно.") from exc
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "Размер изображения превышает 12 МБ.")
        if not data:
            raise HTTPException(422, "Файл изображения пуст.")
        result[key] = {"image_id": key, "caption": item.get("caption"),
                       "data_base64": b64encode(data).decode("ascii")}
    return list(result.values())


def export_document(draft: DocumentDraft, options: ProjectExportRequest) -> Response:
    export_id = uuid4().hex
    payload = draft.model_dump(mode="json", exclude={"images"})
    payload["project_id"] = export_id
    payload["images"] = _images(draft)
    # Select the Word renderer even for a draft with no edited rich sections.
    payload["settings"].setdefault("richSections", {})
    if options.table_of_contents is not None:
        payload["settings"]["tableOfContents"] = options.table_of_contents

    try:
        with TemporaryDirectory(prefix="report-") as directory:
            output = Path(directory) / "report.docx"
            doc_service_client.assemble_from_draft(export_id, payload, output)
            if options.format == "pdf":
                output = output.with_suffix(".pdf")
                doc_service_client.download_pdf(export_id, output)
            content = output.read_bytes()
    except httpx.TimeoutException as exc:
        raise HTTPException(504, "Сервис документов не успел сформировать отчёт.") from exc
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 422:
            raise HTTPException(422, "Сервис документов отклонил содержимое черновика.") from exc
        raise HTTPException(502, "Не удалось сформировать документ.") from exc
    except (httpx.RequestError, RuntimeError) as exc:
        raise HTTPException(502, "Сервис документов недоступен.") from exc

    signature = b"%PDF-" if options.format == "pdf" else b"PK\x03\x04"
    if not content.startswith(signature):
        raise HTTPException(502, "Сервис документов вернул некорректный файл.")
    title = re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]', "_", draft.title_page.lab_title)
    title = title[:80].strip(" .") or "Отчёт"
    filename = quote(f"{title}.{options.format}", safe="")
    return Response(content, media_type=MEDIA_TYPES[options.format], headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{filename}",
        "Cache-Control": "private, no-store",
    })
