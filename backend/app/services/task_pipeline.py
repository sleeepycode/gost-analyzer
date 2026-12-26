from base64 import b64encode
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.project import Project, ProjectSourceType, ProjectStatus
from app.models.task import DocumentTask, TaskStatus
from app.services import orchestrator
from app.services import project_metadata as pm
from app.services.reporting import save_report
from app.services.storage import (
    get_task_output_paths,
    get_report_path,
    save_project_output_files,
)
from app.core.errors import raise_api_error
from app.services.validator import gost_checks, validate_source_document
from app.services.document_draft import load_draft


def _build_uploaded_images_for_doc_service(project: Project | None, meta: dict | None) -> list[dict[str, Any]]:
    if project is None:
        return []
    meta = meta or {}
    images = []
    from app.services.storage import get_project_root
    root = get_project_root(project.id)
    for suggestion in meta.get('image_suggestions') or []:
        if not suggestion.get('applied'):
            continue
        name = suggestion['image_name']
        folder = (root / 'images').resolve()
        image_path = (folder / name).resolve()
        if image_path.parent != folder or not image_path.is_file():
            raise ValueError('Выбранное изображение недоступно. Загрузите его повторно.')
        with image_path.open('rb') as stream:
            data = stream.read(12_000_001)
        if not data or len(data) > 12_000_000:
            raise ValueError('Выберите непустое изображение до 12 МБ.')
        images.append({'image_id': suggestion['id'], 'caption': suggestion.get('caption'),
                       'data_base64': b64encode(data).decode('ascii')})
    return images


def _update_project_status(db: Session, project: Project | None, status: ProjectStatus) -> None:
    if project is None:
        return
    project.status = status
    db.commit()


def run_document_task_pipeline(
    db: Session,
    task: DocumentTask,
    project: Project | None,
    input_path: str,
) -> dict[str, Any]:
    is_blank_project = bool(
        project and str(project.source_type) == ProjectSourceType.BLANK.value
    )

    if not is_blank_project and Path(input_path).stat().st_size == 0:
        task.status = TaskStatus.FAILED
        task.errors = ['Входной файл пустой.']
        db.commit()
        _update_project_status(db, project, ProjectStatus.ERROR)
        raise_api_error('empty_file', 'Входной файл пустой.')

    output_paths = get_task_output_paths(task.id)
    output_pdf = output_paths['pdf']
    output_docx = output_paths['docx']
    report_path = get_report_path(task.id)
    task.input_path = input_path
    # A retry cannot overwrite files being downloaded by an earlier job.
    doc_service_project_id = project.id if is_blank_project else task.id

    metadata_topic: str | None = None
    project_meta = None
    if project:
        project_meta = pm.load(project)
        metadata_topic = pm.topic_value(project_meta)

    draft = None
    if is_blank_project:
        draft = load_draft(project.id)
        if draft is None:
            task.status = TaskStatus.FAILED
            task.errors = ['Черновик проекта не найден.']
            db.commit()
            _update_project_status(db, project, ProjectStatus.ERROR)
            raise_api_error('draft_not_found', 'Черновик проекта не найден.')
        validation = {
            'is_valid': True,
            'errors': [],
            'warnings': [],
            'metrics': {'source_type': ProjectSourceType.BLANK.value},
        }
    else:
        try:
            validation = validate_source_document(input_path)
        except Exception:
            task.status = TaskStatus.FAILED
            task.errors = ['Не удалось прочитать DOCX. Проверьте, что файл не поврежден.']
            db.commit()
            _update_project_status(db, project, ProjectStatus.ERROR)
            raise_api_error(
                'corrupted_docx',
                'Не удалось прочитать DOCX. Проверьте, что файл не поврежден.',
            )

    if not validation['is_valid']:
        report = {
            'status': 'failed',
            'code': 'document_content_invalid',
            'message': validation['errors'][0] if validation['errors'] else 'Документ не прошёл проверку.',
            'errors': validation['errors'],
            'warnings': validation['warnings'],
            'metrics': validation['metrics'],
            'fixes': [],
        }
        save_report(report_path, report)
        task.status = TaskStatus.FAILED
        task.report_path = report_path
        task.errors = validation['errors']
        task.warnings = validation['warnings']
        db.commit()
        _update_project_status(db, project, ProjectStatus.ERROR)
        if project:
            meta = pm.load(project)
            for err in validation['errors']:
                pm.add_error(meta, err)
            pm.save(project, meta)
        return {'type': 'validation_failed', 'report': report}

    _update_project_status(db, project, ProjectStatus.PROCESSING)

    try:
        topic = orchestrator.topic_from_context(task.payload, metadata_topic)
        title_page = orchestrator.title_page_from_form(task.payload)

        _update_project_status(db, project, ProjectStatus.ANALYZING)
        try:
            if is_blank_project:
                draft_payload = draft.model_copy(
                    update={
                        'title_page': draft.title_page.model_copy(update=title_page),
                    }
                ).model_dump(mode='json')
                process_result = orchestrator.run_blank_project_pipeline(
                    draft_payload,
                    doc_service_project_id,
                    output_pdf,
                    output_docx,
                )
            else:
                process_result = orchestrator.run_doc_service_pipeline(
                    Path(input_path),
                    doc_service_project_id,
                    {**title_page, 'include_title_page': (task.payload or {}).get('include_title_page', True)},
                    topic,
                    output_pdf,
                    output_docx,
                    uploaded_images=_build_uploaded_images_for_doc_service(project, project_meta),
                )
        finally:
            _update_project_status(db, project, ProjectStatus.PROCESSING)

        ml_response = process_result.get('ml_response') or process_result
        if output_docx and Path(output_docx).is_file():
            validation['warnings'].extend(gost_checks(output_docx))
        if process_result.get('pdf_unavailable'):
            output_pdf = None
            validation['warnings'].append('Не удалось создать PDF. Отчёт доступен в формате Word.')

        report = {
            'status': 'completed',
            'errors': [],
            'warnings': validation['warnings'],
            'metrics': validation['metrics'],
            'fixes': [],
            'pipeline': {
                'doc_service_project_id': doc_service_project_id,
                'topic': topic,
                'steps': [
                    'validate' if not is_blank_project else 'load_draft',
                    'doc_service.extract' if not is_blank_project else 'doc_service.assemble_from_draft',
                    'doc_service.download_pdf',
                    'doc_service.download_docx' if not is_blank_project else 'doc_service.write_docx',
                ],
            },
            'outputs': {'pdf': output_pdf, 'docx': output_docx},
            'ml_response': ml_response,
        }
    except HTTPException:
        raise
    except Exception as exc:
        task.status = TaskStatus.FAILED
        task.errors = [str(exc)]
        db.commit()
        _update_project_status(db, project, ProjectStatus.ERROR)
        if project:
            try:
                meta = pm.load(project)
                pm.add_error(meta, str(exc))
                pm.save(project, meta)
            except Exception:
                pass
        raise HTTPException(status_code=400, detail=f'Ошибка обработки: {exc}')

    save_report(report_path, report)
    task.status = TaskStatus.COMPLETED
    task.output_path = output_pdf or output_docx
    task.payload = {
        **(task.payload or {}),
        'output_paths': {'pdf': output_pdf, 'docx': output_docx},
    }
    task.report_path = report_path
    task.errors = report['errors']
    task.warnings = report['warnings']
    db.commit()

    if project:
        try:
            project_outputs = save_project_output_files(
                project.id, task.id, output_pdf, output_docx
            )
            meta = pm.load(project)
            pm.set_outputs(meta, docx_path=project_outputs['docx'], pdf_path=project_outputs['pdf'])
            meta['ml_result'] = ml_response
            meta['last_task_report_path'] = report_path
            meta['errors'] = []
            pm.save(project, meta)
        except Exception:
            # Downloads can still use the task files when the extra project copy failed.
            import logging
            logging.getLogger(__name__).exception('Failed to copy task output for project %s', project.id)
        _update_project_status(db, project, ProjectStatus.READY)

    return {
        'type': 'success',
        'report': report,
        'output_path': output_pdf,
        'output_docx_path': output_docx,
        'report_path': report_path,
    }
