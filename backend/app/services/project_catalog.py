"""Project summaries for the authenticated user's dashboard."""

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.project import Project, ProjectSourceType, ProjectStatus
from app.schemas.project import ProjectListResponse, ProjectSummary


def touch_draft(project: Project, title: str) -> None:
    project.payload = {**(project.payload or {}), "draft_title": title.strip()}
    project.updated_at = datetime.utcnow()
    if project.source_type == ProjectSourceType.BLANK.value:
        project.status = ProjectStatus.DRAFT


def _legacy_title(project: Project) -> str:
    # Old reports have no database title. Avoid storage helpers that create missing folders.
    root = Path(settings.projects_dir) / project.id
    for filename in ("document.json", "metadata.json"):
        try:
            data = json.loads((root / filename).read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                continue
            title_page = data.get("title_page")
            name = title_page.get("lab_title") if isinstance(title_page, dict) else data.get("title")
            if isinstance(name, str) and name.strip():
                return name.strip()
        except (OSError, ValueError):
            continue
    return ""


def summarize(project: Project) -> ProjectSummary:
    payload = project.payload or {}
    title = payload.get("display_title") or payload.get("draft_title")
    if not title and project.source_type == ProjectSourceType.BLANK.value and "draft_title" not in payload:
        title = _legacy_title(project)
    return ProjectSummary(
        project_id=project.id, user_id=project.user_id,
        title=title or project.source_filename or "Без названия",
        source_filename=project.source_filename, source_type=project.source_type,
        status=project.status.value,
        created_at=project.created_at.replace(tzinfo=timezone.utc),
        updated_at=project.updated_at.replace(tzinfo=timezone.utc),
    )


def list_for_user(db: Session, user_id: str, q: str, status: ProjectStatus | None,
                  source_type: ProjectSourceType | None, sort: str, order: str,
                  limit: int, offset: int) -> ProjectListResponse:
    query = select(Project).where(Project.user_id == user_id)
    if status:
        query = query.where(Project.status == status)
    if source_type:
        query = query.where(Project.source_type == source_type.value)

    # Python casefold handles Cyrillic equally on SQLite and PostgreSQL.
    needle = q.strip().casefold()
    if not needle and sort in ("updated_at", "created_at"):
        column = Project.updated_at if sort == "updated_at" else Project.created_at
        ordering = (column.desc(), Project.id.desc()) if order == "desc" else (column, Project.id)
        total = db.scalar(select(func.count()).select_from(query.subquery()))
        page = query.order_by(*ordering).offset(offset).limit(limit)
        return ProjectListResponse(items=[summarize(p) for p in db.scalars(page)],
                                   total=total, limit=limit, offset=offset)

    rows = [summarize(project) for project in db.scalars(query)]
    if needle:
        rows = [row for row in rows if needle in row.title.casefold()
                or needle in (row.source_filename or "").casefold()]

    def key(row: ProjectSummary):
        value = row.title.casefold() if sort == "title" else getattr(row, sort)
        return value, row.project_id

    rows.sort(key=key, reverse=order == "desc")
    return ProjectListResponse(items=rows[offset:offset + limit], total=len(rows), limit=limit, offset=offset)
