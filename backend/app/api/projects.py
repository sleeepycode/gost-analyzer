from datetime import datetime
from typing import Literal
from pathlib import Path
import shutil

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.services.document_export import MEDIA_TYPES, export_document
from app.core.config import settings
from app.core.errors import check_upload_size, require_docx_upload, require_image_upload, raise_api_error
from app.models.project import Project, ProjectSourceType, ProjectStatus
from app.models.task import DocumentTask, TaskStatus
from app.schemas.project import (
    ProjectListResponse, ProjectRenameRequest, ProjectSummary,
    ProjectUploadResponse,
    ProjectCreateRequest,
    ProjectExportRequest,
    ProjectCreateResponse,
    ProjectDraftResponse,
    ProjectDraftUpdateRequest,
    ProjectStatusResponse,
    ProjectDeleteResponse,
    ProjectAnalysisResponse,
    ProjectFileUploadResponse,
    ProjectProcessResponse,
    ProjectSuggestionsResponse,
    ApplySuggestionsBody,
    ApplySuggestionsResponse,
)
from app.services.project_catalog import list_for_user, summarize, touch_draft
from app.services import orchestrator
from app.services.content_review import ReviewRequest, approved_copy, review_project
from app.services import project_metadata as pm
from app.services.download_files import resolve_project_output
from app.services.image_suggestions_engine import build_image_suggestions_from_metadata
from app.services.ml_image_analysis import register_uploaded_image_in_metadata
from app.services.project_docx import resolve_primary_project_docx
from app.services.storage import (
    ensure_project_dirs,
    get_project_draft_path,
    get_project_root,
    save_project_source_file,
    copy_project_file_to_task_input,
)
from app.services.document_draft import build_default_draft, load_draft, save_draft
from app.services.task_pipeline import run_document_task_pipeline

router = APIRouter(prefix="/projects", tags=["projects"])


def _check_user(user: User, user_id: str | None) -> str:
    if user_id is not None and user_id != user.id:
        raise HTTPException(403, "Идентификатор не соответствует текущему пользователю.")
    return user.id


def _owned_project(project_id: str, db: Session, user: User, *, lock: bool = False) -> Project:
    project = db.get(Project, project_id, with_for_update=lock)
    if not project:
        raise HTTPException(404, "Проект не найден.")
    if project.user_id != user.id:
        raise HTTPException(403, "Проект принадлежит другому пользователю.")
    return project


@router.get("")
def list_projects(
    q: str = Query("", max_length=255),
    status: ProjectStatus | None = None,
    source_type: ProjectSourceType | None = None,
    sort: Literal["updated_at", "created_at", "title"] = "updated_at",
    order: Literal["asc", "desc"] = "desc",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectListResponse:
    return list_for_user(db, current_user.id, q, status, source_type, sort, order, limit, offset)


@router.patch("/{project_id}")
def rename_project(
    project_id: str,
    body: ProjectRenameRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectSummary:
    project = _owned_project(project_id, db, current_user, lock=True)
    project.payload = {**(project.payload or {}), "display_title": body.title}
    db.commit()
    return summarize(project)


@router.post("", response_model=ProjectCreateResponse, status_code=201)
def create_blank_project(
    body: ProjectCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = Project(
        user_id=_check_user(current_user, body.user_id),
        status=ProjectStatus.DRAFT,
        source_type=ProjectSourceType.BLANK.value,
        source_filename=None,
        source_path=None,
        metadata_path="",
        payload={"draft_title": body.title.strip()},
    )
    db.add(project)
    db.flush()
    ensure_project_dirs(project.id)

    draft = build_default_draft(project.id, body.title)
    draft_path = save_draft(draft)
    meta = pm.empty(
        project.id,
        status=ProjectStatus.DRAFT.value,
        source_type=ProjectSourceType.BLANK.value,
    )
    meta["title"] = body.title.strip()
    meta["draft_path"] = draft_path
    meta["draft_version"] = draft.version
    pm.save(project, meta)
    db.commit()
    db.refresh(project)

    return ProjectCreateResponse(
        project_id=project.id,
        user_id=body.user_id,
        source_type=ProjectSourceType.BLANK.value,
        status=project.status.value,
        title=body.title.strip(),
    )


@router.post("/upload", response_model=ProjectUploadResponse)
def upload_project_file(
    file: UploadFile = File(...),
    user_id: str | None = Form(default=None),
    topic: str | None = Form(default=None, description="Тема работы для ML"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise_api_error("invalid_file_format", "Имя файла отсутствует.")
    require_docx_upload(file.filename)
    check_upload_size(file.size, 100 * 1024 * 1024, '100 МиБ')

    project = Project(
        user_id=_check_user(current_user, user_id),
        status=ProjectStatus.UPLOADED,
        source_type=ProjectSourceType.DOCX.value,
        source_filename=Path(file.filename).name,
        source_path="",
        metadata_path="",
        payload=None,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    try:
        source_path = save_project_source_file(project.id, file)
    except ValueError:
        project.status = ProjectStatus.ERROR
        db.commit()
        raise_api_error("invalid_file_format", "Некорректный формат файла. Поддерживается только DOCX.")

    meta = pm.empty(
        project.id,
        status=ProjectStatus.UPLOADED.value,
        topic=(topic or "").strip() or None,
        source_filename=project.source_filename,
        source_type=ProjectSourceType.DOCX.value,
    )
    pm.set_input_file(meta, source_path)
    metadata_path = pm.save(project, meta)

    project.source_path = source_path
    project.metadata_path = metadata_path
    project.status = ProjectStatus.UPLOADED
    db.commit()

    return ProjectUploadResponse(
        project_id=project.id,
        status=project.status.value,
        source_filename=project.source_filename,
    )


@router.get("/{project_id}", response_model=ProjectStatusResponse)
def get_project_status(project_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = _owned_project(project_id, db, current_user)

    return ProjectStatusResponse(
        project_id=project.id,
        user_id=project.user_id,
        status=project.status.value,
        source_type=str(project.source_type),
        source_filename=project.source_filename,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.get("/{project_id}/draft", response_model=ProjectDraftResponse)
def get_project_draft(
    project_id: str,
    user_id: str = Query(..., description="Идентификатор пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned_project(project_id, db, current_user)
    _check_user(current_user, user_id)

    draft = load_draft(project_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Черновик проекта не найден.")

    return ProjectDraftResponse(
        project_id=project.id,
        source_type=str(project.source_type),
        version=draft.version,
        draft=draft,
    )


@router.put("/{project_id}/draft", response_model=ProjectDraftResponse)
def update_project_draft(
    project_id: str,
    body: ProjectDraftUpdateRequest,
    user_id: str = Query(..., description="Идентификатор пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned_project(project_id, db, current_user, lock=True)
    _check_user(current_user, user_id)

    current_draft = load_draft(project_id)
    if current_draft is None:
        raise HTTPException(status_code=404, detail="Черновик проекта не найден.")
    if body.version != current_draft.version:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "draft_version_conflict",
                "message": "Черновик уже изменён. Сначала загрузите актуальную версию.",
                "details": {"current_version": current_draft.version},
            },
        )
    if body.draft.project_id != project.id:
        raise HTTPException(status_code=422, detail="project_id черновика не совпадает с проектом.")

    next_draft = body.draft.model_copy(
        update={
            "source_type": str(project.source_type),
            "version": current_draft.version + 1,
        }
    )
    touch_draft(project, next_draft.title_page.lab_title)
    draft_path = save_draft(next_draft)
    meta = pm.load(project)
    meta["draft_path"] = draft_path
    meta["draft_version"] = next_draft.version
    meta["title"] = next_draft.title_page.lab_title.strip()
    pm.save(project, meta)
    db.commit()

    return ProjectDraftResponse(
        project_id=project.id,
        source_type=str(project.source_type),
        version=next_draft.version,
        draft=next_draft,
    )


@router.get("/{project_id}/images/{filename}")
def project_image(project_id: str, filename: str, current_user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    project = _owned_project(project_id, db, current_user)
    require_image_upload(filename)
    folder = get_project_root(project.id) / "images"
    path = folder / filename
    if (Path(filename).name != filename or "\\" in filename or folder.is_symlink()
            or path.is_symlink() or not path.is_file()):
        raise HTTPException(404, "Изображение не найдено.")
    return FileResponse(path, headers={"Cache-Control": "private, no-store",
                                       "X-Content-Type-Options": "nosniff"})


@router.post("/{project_id}/files", response_model=ProjectFileUploadResponse)
def upload_project_additional_file(
    project_id: str,
    file: UploadFile = File(...),
    user_id: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned_project(project_id, db, current_user)
    _check_user(current_user, user_id)
    if not file.filename:
        raise_api_error("invalid_file_format", "Имя файла отсутствует.")
    require_image_upload(file.filename)
    check_upload_size(file.size, 12_000_000, '12 МБ')

    try:
        file_path = save_project_source_file(project_id, file)
    except ValueError:
        raise_api_error(
            "invalid_file_format",
            "Некорректный формат файла. Для доп. загрузки поддерживаются только PNG и JPG.",
        )

    path_obj = Path(file_path)
    file_type = "image" if path_obj.parent.name == "images" else "input"

    meta = pm.load(project)
    if file_type == "image":
        pm.append_image(meta, path_obj.name)
        register_uploaded_image_in_metadata(meta, project.id, path_obj)
    else:
        pm.set_input_file(meta, file_path)
    pm.save(project, meta)
    project.updated_at = datetime.utcnow()
    db.commit()

    return ProjectFileUploadResponse(
        project_id=project.id,
        status=project.status.value,
        file_path=file_path,
        file_type=file_type,
    )


@router.post("/{project_id}/export", response_class=FileResponse, responses={
    200: {"content": {mime: {"schema": {"type": "string", "format": "binary"}} for mime in MEDIA_TYPES.values()}},
})
def export_project(
    project_id: str,
    body: ProjectExportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Скачать сохранённую версию черновика без запуска ML."""
    project = _owned_project(project_id, db, current_user)
    if project.source_type != ProjectSourceType.BLANK.value:
        raise HTTPException(422, "Экспорт доступен только для проектов редактора.")
    draft = load_draft(project.id)
    if draft is None:
        raise HTTPException(404, "Черновик проекта не найден.")
    if draft.project_id != project.id:
        raise HTTPException(422, "Черновик не соответствует проекту.")
    if draft.version != body.version:
        raise HTTPException(409, detail={
            "code": "draft_version_conflict",
            "message": "Версия черновика изменилась. Обновите документ перед экспортом.",
            "details": {"current_version": draft.version},
        })
    # A user can edit the report while the document service renders an older version.
    db.commit()
    response = export_document(draft, body)
    project = _owned_project(project_id, db, current_user, lock=True)
    latest = load_draft(project_id)
    if latest and latest.version == body.version and project.status not in (
        ProjectStatus.PROCESSING, ProjectStatus.ANALYZING
    ):
        project.status = ProjectStatus.READY
        db.commit()
    return response


@router.post("/{project_id}/review")
def review_content(project_id: str, body: ReviewRequest, current_user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    project = _owned_project(project_id, db, current_user)
    db.expunge(project)
    db.commit()
    return review_project(project, body)


@router.post("/{project_id}/process", response_model=ProjectProcessResponse)
def process_project_document(
    project_id: str,
    user_id: str = Form(...),
    include_title_page: bool = Form(True),
    faculty: str = Form(""),
    department: str = Form(""),
    student_group: str = Form(""),
    lab_title: str = Form(""),
    lab_number: str = Form(""),
    review_selection: str | None = Form(None),
    student_name: str = Form(""),
    reviewer_name: str = Form(""),
    discipline: str = Form(""),
    topic: str | None = Form(default=None, description="Тема для ML (если не задана при upload)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Связка doc-service: extract → apply_ml_changes → download PDF + DOCX.
    """
    project = _owned_project(project_id, db, current_user, lock=True)
    _check_user(current_user, user_id)
    if project.status in (ProjectStatus.PROCESSING, ProjectStatus.ANALYZING):
        raise HTTPException(409, "Проект уже обрабатывается.")

    is_blank_project = str(project.source_type) == ProjectSourceType.BLANK.value
    docx_path = None if is_blank_project else resolve_primary_project_docx(project)
    if not is_blank_project and not docx_path:
        project.status = ProjectStatus.ERROR
        db.commit()
        meta = pm.load(project)
        pm.add_error(meta, "В проекте нет DOCX для обработки (нужен .docx в загрузке или в input/).")
        pm.save(project, meta)
        raise HTTPException(status_code=400, detail="В проекте нет DOCX для обработки.")

    if include_title_page and not all(value.strip() for value in (
        faculty, department, student_group, lab_title, student_name, reviewer_name, discipline
    )):
        raise HTTPException(422, "Заполните данные титульного листа или отключите его добавление.")

    revised = approved_copy(docx_path, review_selection) if review_selection and docx_path else None
    payload = {
        "include_title_page": include_title_page,
        "faculty": faculty,
        "department": department,
        "student_group": student_group,
        "lab_title": lab_title,
        "lab_number": lab_number,
        "student_name": student_name,
        "reviewer_name": reviewer_name,
        "discipline": discipline,
    }

    task = DocumentTask(
        user_id=user_id,
        project_id=project_id,
        original_filename="document.json" if is_blank_project else docx_path.name,
        input_path=str(get_project_draft_path(project_id)) if is_blank_project else "",
        payload=payload,
        status=TaskStatus.CREATED,
        errors=[],
        warnings=[],
    )
    db.add(task)
    db.flush()
    try:
        if not is_blank_project:
            task.input_path = copy_project_file_to_task_input(task.id, docx_path, revised)
    except OSError as exc:
        db.rollback()
        raise HTTPException(503, "Не удалось подготовить копию отчёта. Повторите попытку.") from exc
    input_path = task.input_path
    project.status = ProjectStatus.PROCESSING
    db.commit()
    db.refresh(task)

    if topic and topic.strip():
        meta = pm.load(project)
        meta["topic"] = topic.strip()
        pm.save(project, meta)

    try:
        result = run_document_task_pipeline(db, task, project, input_path)
    except HTTPException as exc:
        meta = pm.load(project)
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        pm.add_error(meta, detail)
        pm.save(project, meta)
        raise

    db.refresh(task)
    db.refresh(project)

    if result["type"] == "validation_failed":
        report = result["report"]
        db.refresh(project)
        return ProjectProcessResponse(
            project_id=project.id,
            task_id=task.id,
            status=project.status.value,
            report=report,
        )

    db.refresh(project)
    return ProjectProcessResponse(
        project_id=project.id,
        task_id=task.id,
        status=project.status.value,
        report=result["report"],
    )


@router.get("/{project_id}/suggestions", response_model=ProjectSuggestionsResponse)
def get_image_suggestions(
    project_id: str,
    user_id: str = Query(..., description="Идентификатор пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned_project(project_id, db, current_user)
    _check_user(current_user, user_id)

    meta = pm.load(project)
    suggestions = build_image_suggestions_from_metadata(project.id, meta)
    meta["image_suggestions"] = suggestions
    pm.save(project, meta)

    return ProjectSuggestionsResponse(
        project_id=project.id,
        status=project.status.value,
        suggestions=suggestions,
    )


@router.post("/{project_id}/suggestions/apply", response_model=ApplySuggestionsResponse)
def apply_image_suggestions(
    project_id: str,
    body: ApplySuggestionsBody,
    user_id: str = Query(..., description="Идентификатор пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned_project(project_id, db, current_user)
    _check_user(current_user, user_id)

    meta = pm.load(project)
    suggestions = meta.get("image_suggestions") or []
    applied: list[str] = []
    id_set = set(body.suggestion_ids)
    for item in suggestions:
        item["applied"] = item.get("id") in id_set
        if item["applied"]:
            applied.append(item["id"])
    meta["image_suggestions"] = suggestions
    pm.save(project, meta)
    project.updated_at = datetime.utcnow()
    db.commit()

    return ApplySuggestionsResponse(project_id=project.id, status=project.status.value, applied_ids=applied)


@router.get("/{project_id}/download")
def download_project_result(
    project_id: str,
    user_id: str = Query(..., description="Идентификатор пользователя"),
    format: str = Query(
        default='pdf',
        alias='format',
        description='Формат: pdf или docx',
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned_project(project_id, db, current_user)
    _check_user(current_user, user_id)

    fmt = format.lower().strip()
    path, media_type, filename = resolve_project_output(db, project_id, fmt)
    return FileResponse(str(path), media_type=media_type, filename=filename)


@router.delete("/{project_id}", response_model=ProjectDeleteResponse)
def delete_project(
    project_id: str,
    user_id: str | None = Query(None, description="Идентификатор пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned_project(project_id, db, current_user, lock=True)
    _check_user(current_user, user_id)

    if project.status in (ProjectStatus.PROCESSING, ProjectStatus.ANALYZING):
        raise HTTPException(409, "Дождитесь окончания обработки проекта.")

    root = Path(settings.projects_dir).resolve()
    project_dir = root / project_id
    if project_dir.resolve().parent != root or project_dir.is_symlink() or project_dir.resolve() != project_dir:
        raise HTTPException(409, "Некорректный каталог проекта.")

    tasks = db.scalars(select(DocumentTask).where(DocumentTask.project_id == project_id)).all()
    for task in tasks:
        # Only delete this task's own artifacts outside the project directory.
        for directory, suffix in ((settings.input_dir, ".docx"), (settings.output_dir, ".docx"),
                                  (settings.output_dir, ".pdf"), (settings.report_dir, ".json")):
            folder = Path(directory).resolve()
            path = folder / (task.id + suffix)
            if path.parent == folder and task.user_id == current_user.id:
                path.unlink(missing_ok=True)
        db.delete(task)

    if project_dir.exists():
        shutil.rmtree(project_dir)
    db.delete(project)
    db.commit()
    return ProjectDeleteResponse(project_id=project_id, status="deleted")


@router.post("/{project_id}/analyze", response_model=ProjectAnalysisResponse)
def analyze_project(
    project_id: str,
    user_id: str = Query(..., description="Идентификатор пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned_project(project_id, db, current_user)
    _check_user(current_user, user_id)

    try:
        docx_path = resolve_primary_project_docx(project)
        if not docx_path:
            raise HTTPException(status_code=400, detail="В проекте нет DOCX для анализа.")

        meta = pm.load(project)
        topic_value = orchestrator.topic_from_context(None, pm.topic_value(meta, project.source_filename))

        project.status = ProjectStatus.PROCESSING
        db.commit()
        raw = orchestrator.extract_via_doc_service(docx_path, project.id)
        preview = orchestrator.normalize_extract_for_frontend(raw)
        analysis_result = {
            "project_id": project.id,
            "topic": topic_value,
            "preview": preview,
            "note": "Превью текста через doc-service. Оформление — POST /projects/{id}/process.",
        }

        project.status = ProjectStatus.READY
        db.commit()
        meta["analysis"] = analysis_result
        meta["errors"] = []
        pm.save(project, meta)
        return ProjectAnalysisResponse(project_id=project.id, status=project.status.value, analysis=analysis_result)
    except Exception as exc:
        project.status = ProjectStatus.ERROR
        db.commit()
        meta = pm.load(project)
        pm.add_error(meta, str(exc))
        pm.save(project, meta)
        raise HTTPException(status_code=400, detail=f"Ошибка анализа: {str(exc)}")


@router.get("/{project_id}/analysis", response_model=ProjectAnalysisResponse)
def get_project_analysis(
    project_id: str,
    user_id: str = Query(..., description="Идентификатор пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned_project(project_id, db, current_user)
    _check_user(current_user, user_id)

    meta = pm.load(project)
    analysis = meta.get("analysis")
    if not analysis:
        raise HTTPException(status_code=404, detail="Результат анализа пока отсутствует.")

    return ProjectAnalysisResponse(project_id=project.id, status=project.status.value, analysis=analysis)
