from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from uuid import uuid4
from zipfile import BadZipFile
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
import shutil
import json
from app.services.document_assembler import assemble_full_document, convert_docx_to_pdf, valid_pdf
from app.services.ml_client import analyze_document_with_ml
from app.services.form_service import save_form_data, get_form_data
from app.services.docx_parser import parse_docx
from app.services.legacy_adapter import to_legacy
from app.services.docx_core import ensure_project_dir, save_json
from app.schemas.draft import DraftBuildRequest
from app.services.draft_assembler import assemble_draft_document


router = APIRouter(prefix='/documents', tags=['documents'])




@router.post('/extract')
def extract(file: UploadFile = File(...), project_id: str | None = Form(None)):
    if not file.filename.lower().endswith('.docx'):
        raise HTTPException(status_code=400, detail='Only .docx allowed')

    project_id = project_id or uuid4().hex
    project_dir = ensure_project_dir(project_id)

    in_path = project_dir / f'{project_id}.docx'
    with in_path.open('wb') as f:
        shutil.copyfileobj(file.file, f)

    media_dir = project_dir / 'media'
    media_dir.mkdir(parents=True, exist_ok=True)

    # Новый конвейер: parse -> legacy
    try:
        parsed = parse_docx(in_path, media_dir, project_id=project_id)
    except (BadZipFile, PackageNotFoundError, XMLSyntaxError, ValueError, KeyError) as exc:
        raise HTTPException(422, 'Файл повреждён или не является документом Word.') from exc
    legacy = to_legacy(parsed)

    # Сохраняем ОБА формата: новый (для внутреннего использования)
    # и старый (для совместимости).
    save_json(project_dir / 'parsed.json', parsed.to_dict())
    save_json(project_dir / 'extract_response.json', legacy)

    return JSONResponse(content={
        'project_id': project_id,
        'has_title_page': parsed.metadata['has_title_page'],
        'paragraphs': legacy.get('paragraphs', []),
        'tables': legacy.get('tables', []),
        'images': legacy.get('images', []),
    })

@router.get('/health')
async def health():
    return {'status': 'ok'}


@router.post('/assemble-from-draft')
def assemble_from_draft(body: DraftBuildRequest):
    try:
        result = assemble_draft_document(body.project_id, body.draft)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'Assembly failed: {exc}') from exc

    return FileResponse(
        path=result['output_path'],
        filename=f"{body.project_id}_result.docx",
        media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    )


@router.post('/apply_ml_changes')
def apply_ml_changes_endpoint(
    body: dict,
):
    """
    Полный пайплайн: извлечение → ML правки → сборка → ГОСТ → титульный лист
    
    Принимает JSON:
    {
        "project_id": "string",
        "ml_response": { ... },  # полный ответ от ML
        "title_page": { ... }     # данные титульного листа
    }
    
    Возвращает готовый DOCX файл
    """
    
    # Извлекаем параметры
    project_id = body.get('project_id')
    ml_response = body.get('ml_response')
    title_page_data = body.get('title_page')
    topic = body.get('topic') or 'лабораторная работа'
    uploaded_images = body.get('uploaded_images') or []
    
    # Валидация
    if not project_id:
        raise HTTPException(status_code=400, detail='project_id is required')
    if not title_page_data:
        raise HTTPException(status_code=400, detail='title_page is required')

    # Если backend №1 не передал готовый ml_response, Doc Service сам берёт extract_response.json
    # и вызывает ML. Это основной production-пайплайн.
    if not ml_response:
        project_dir = ensure_project_dir(project_id)
        extracted_path = project_dir / 'extract_response.json'
        if not extracted_path.exists():
            raise HTTPException(status_code=404, detail='extract_response.json not found')
        with open(extracted_path, 'r', encoding='utf-8') as f:
            extracted_structure = json.load(f)
        ml_response = analyze_document_with_ml(project_id, extracted_structure, topic)

    # Пользовательские картинки, загруженные в Backend №1, добавляем в ML response,
    # чтобы document_assembler вставил их в итоговый DOCX.
    if not isinstance(ml_response, dict):
        ml_response = {'success': False}
    ml_response['uploaded_images'] = uploaded_images
    
    # Вызываем основную логику
    result = assemble_full_document(
        project_id=project_id,
        ml_response=ml_response,
        title_page_data=title_page_data,
        output_filename=f'{project_id}_final.docx'
    )
    
    # Проверяем результат
    if result.get('status') != 'completed':
        raise HTTPException(
            status_code=500, 
            detail=result.get('error', 'Assembly failed')
        )
    
    if body.get('return_analysis'):
        summary = {k: ml_response[k] for k in ('success', 'found_sections', 'missing_sections', 'meta')
                   if k in ml_response}
        return {'status': 'completed', 'project_id': project_id, 'ml_response': summary}

    # Возвращаем готовый файл
    return FileResponse(
        path=result['output_path'],
        filename=f'{project_id}_result.docx',
        media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )

@router.get('/download/{project_id}')
async def download_result(
    project_id: str,
):
    """
    Скачать готовый документ по project_id
    
    Ищет файлы в порядке приоритета:
    1. {project_id}_final.docx
    2. {project_id}_result.docx  
    3. {project_id}.docx
    """
    
    project_dir = ensure_project_dir(project_id)
    
    # Возможные имена файлов (в порядке приоритета)
    possible_filenames = [
        f'{project_id}_final.docx',
        f'{project_id}_result.docx',
        f'{project_id}.docx'
    ]
    
    # Ищем первый существующий файл
    output_path = None
    for filename in possible_filenames:
        candidate = project_dir / filename
        if candidate.exists():
            output_path = candidate
            break
    
    if not output_path:
        raise HTTPException(
            status_code=404, 
            detail=f'Файл не найден. Искали: {", ".join(possible_filenames)} в {project_dir}'
        )
    
    return FileResponse(
        path=str(output_path),
        filename=f'{project_id}_result.docx',
        media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )

@router.get('/info/{project_id}')
async def get_project_info(
    project_id: str,
):
    """
    Получить информацию о проекте: какие файлы существуют
    """
    
    project_dir = ensure_project_dir(project_id)
    
    files = []
    for file in project_dir.glob('*'):
        if file.is_file():
            files.append({
                'name': file.name,
                'size': file.stat().st_size,
                'modified': file.stat().st_mtime
            })
    
    extracted_path = project_dir / 'extract_response.json'
    has_extracted = extracted_path.exists()
    
    merged_path = project_dir / 'merged_structure.json'
    has_merged = merged_path.exists()
    
    return {
        'project_id': project_id,
        'project_dir': str(project_dir),
        'has_extracted_data': has_extracted,
        'has_merged_data': has_merged,
        'files': files
    }

@router.get('/download-pdf/{project_id}')
def download_pdf(project_id: str,):
    """
    Скачать готовый документ в формате PDF
    
    Конвертирует DOCX в PDF и возвращает файл.
    Если PDF уже существует, возвращает его.
    """
    
    project_dir = ensure_project_dir(project_id)
    
    possible_docx = [
        project_dir / f'{project_id}_final.docx',
        project_dir / f'{project_id}_result.docx',
        project_dir / f'{project_id}.docx'
    ]
    
    docx_path = None
    for candidate in possible_docx:
        if candidate.exists():
            docx_path = candidate
            break
    
    if not docx_path:
        raise HTTPException(
            status_code=404,
            detail=f'DOCX file not found for project {project_id}. Looked for: {", ".join([str(f) for f in possible_docx])}'
        )
    
    pdf_path = project_dir / f'{project_id}.pdf'
    
    if pdf_path.exists():
        docx_mtime = docx_path.stat().st_mtime
        pdf_mtime = pdf_path.stat().st_mtime
        if pdf_mtime > docx_mtime and valid_pdf(pdf_path):
            return FileResponse(
                path=str(pdf_path),
                filename=f'{project_id}.pdf',
                media_type='application/pdf'
            )
    
    if not convert_docx_to_pdf(str(docx_path), str(pdf_path)):
        raise HTTPException(
            status_code=500,
            detail='Failed to convert DOCX to PDF. Check that Microsoft Word or LibreOffice is installed.'
        )
    
    return FileResponse(
        path=str(pdf_path),
        filename=f'{project_id}.pdf',
        media_type='application/pdf'
    )



@router.post('/extract-and-analyze')
def extract_and_analyze(
    file: UploadFile = File(...),
    form_data: str = Form(...)  # JSON строка с данными формы
):
    """
    Полный пайплайн:
    1. Извлекает структуру из DOCX
    2. Сохраняет данные формы
    3. Отправляет в ML
    4. Возвращает ml_response
    """
    import json
    
    # Парсим данные формы
    try:
        form_data_dict = json.loads(form_data)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail='Invalid form_data JSON')
    
    # 1. Извлекаем DOCX
    if not file.filename.lower().endswith('.docx'):
        raise HTTPException(status_code=400, detail='Only .docx allowed')
    
    project_id = uuid4().hex
    project_dir = ensure_project_dir(project_id)
    
    # Сохраняем файл
    in_path = project_dir / f'{project_id}.docx'
    with in_path.open('wb') as f:
        shutil.copyfileobj(file.file, f)
    
    media_dir = project_dir / 'media'
    media_dir.mkdir(parents=True, exist_ok=True)
    
    # Извлекаем структуру
    try:
        parsed = parse_docx(in_path, media_dir, project_id=project_id)
    except (BadZipFile, PackageNotFoundError, XMLSyntaxError, ValueError, KeyError) as exc:
        raise HTTPException(422, 'Файл повреждён или не является документом Word.') from exc
    save_json(project_dir / 'parsed.json', parsed.to_dict())
    result = to_legacy(parsed)
    save_json(project_dir / 'extract_response.json', result)
    
    # 2. Сохраняем данные формы
    save_form_data(project_id, form_data_dict)
    
    # 3. Отправляем в ML
    topic = form_data_dict.get('lab_title', '')
    ml_response = analyze_document_with_ml(project_id, result, topic)
    
    # Сохраняем ответ ML
    save_json(project_dir / 'ml_response.json', ml_response)
    
    return {
        'project_id': project_id,
        'ml_response': ml_response
    }


@router.post('/apply-ml-changes-from-storage')
def apply_ml_changes_from_storage(
    project_id: str = Form(...)
):
    """
    Применяет сохранённые ML правки к документу
    """
    
    project_dir = ensure_project_dir(project_id)
    
    # Загружаем ml_response
    ml_response_path = project_dir / 'ml_response.json'
    if not ml_response_path.exists():
        raise HTTPException(status_code=404, detail='ml_response.json not found')
    
    with open(ml_response_path, 'r', encoding='utf-8') as f:
        ml_response = json.load(f)
    
    # Загружаем данные формы
    title_page_data = get_form_data(project_id)
    if not title_page_data:
        raise HTTPException(status_code=404, detail='form.json not found')
    
    result = assemble_full_document(
        project_id=project_id,
        ml_response=ml_response,
        title_page_data=title_page_data,
        output_filename=f'{project_id}_final.docx'
    )
    
    if result.get('status') != 'completed':
        raise HTTPException(status_code=500, detail=result.get('error', 'Assembly failed'))
    
    return FileResponse(
        path=result['output_path'],
        filename=f'{project_id}_result.docx',
        media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )

@router.get('/debug-ml-payload/{project_id}')
async def debug_ml_payload(project_id: str):
    """
    Посмотреть payload, который Doc Service отправил в ML.
    """
    project_dir = ensure_project_dir(project_id)
    payload_path = project_dir / 'ml_request_payload.json'

    if not payload_path.exists():
        raise HTTPException(status_code=404, detail='ml_request_payload.json not found')

    with open(payload_path, 'r', encoding='utf-8') as f:
        return json.load(f)
