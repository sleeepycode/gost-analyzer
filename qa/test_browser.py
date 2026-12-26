from playwright.sync_api import expect, sync_playwright
import pytest

from conftest import URL, word


@pytest.fixture
def page():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        context = browser.new_context(viewport={'width': 1366, 'height': 850})
        tab = context.new_page()
        tab.set_default_timeout(8000)
        errors = []
        tab.on('pageerror', lambda e: errors.append(str(e)))
        try:
            yield tab
        finally:
            browser.close()
        assert not errors, errors


def login(page, user):
    page.goto(URL + '/login?start=history')
    page.locator('#email').fill(user.login['email'])
    page.locator('#password').fill(user.login['password'])
    page.locator('button[type=submit]').click()
    page.wait_for_url(URL+'/history')


def test_ui01(page, owner):
    for i in range(11):
        owner.create(f'Работа {i:02}')
    login(page, owner)
    page.get_by_role('button', name='Далее', exact=True).click()
    expect(page.get_by_role('link', name='Работа 00', exact=True)).to_be_visible()
    page.get_by_label('Поиск проектов').fill('Работа 05')
    page.get_by_label('Переименовать «Работа 05»').click()
    page.get_by_label('Название проекта').fill('Работа 05 новая')
    page.get_by_role('dialog').get_by_text('Сохранить').click()
    page.get_by_label('Удалить «Работа 05 новая»').click()
    page.get_by_text('Отмена', exact=True).click()
    expect(page.get_by_role('link', name='Работа 05 новая')).to_be_visible()
    assert owner.call('GET', '/projects').json()['total'] == 11


def test_upload_without_cover_skips_editor(page, owner):
    login(page, owner)
    page.goto(URL+'/project/new/blank')
    page.get_by_label('Добавить титульный лист', exact=False).uncheck()
    page.get_by_role('button', name='Загрузить DOCX и оформить').click()
    page.wait_for_url('**/project/new')
    assert owner.call('GET', '/projects').json()['total'] == 0
    page.locator('input[accept^=".docx"]').set_input_files({
        'name': 'Текст.docx', 'buffer': word(64, 64),
        'mimeType': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    })
    page.get_by_role('button', name='Далее →').click()
    expect(page.get_by_label('Добавить титульный лист', exact=False)).not_to_be_checked()
    expect(page.get_by_text('Факультет *')).not_to_be_visible()
    page.get_by_role('button', name='Далее →').click()
    expect(page.get_by_role('button', name='3. Изображения')).to_have_attribute('aria-current', 'step')


def test_ui02(page, owner):
    login(page, owner)
    page.goto(URL+'/project/new/blank')
    title = page.get_by_label('Название работы', exact=True)
    title.fill('Проверка редактора')
    page.get_by_role('button', name='Создать в редакторе').click()
    page.wait_for_url('**/edit')
    area = page.locator('.ProseMirror[contenteditable=true]').first
    with page.expect_response(lambda r: r.request.method == 'PUT' and '/draft' in r.url) as saved:
        area.click()
        page.keyboard.insert_text('Контрольный текст')
        page.keyboard.press('Control+s')
    assert saved.value.status == 200
    expect(page.get_by_text('✓ Сохранено', exact=True)).to_be_visible()
    page.reload()
    expect(page.locator('input[aria-label="Название работы"]')).to_have_value('Проверка редактора')
    expect(area).to_contain_text('Контрольный текст')


def open_report(page, processed):
    user, path = processed
    login(page, user)
    title = user.call('GET', '/projects').json()['items'][0]['title']
    page.get_by_role('link', name=title, exact=True).click()
    expect(page.get_by_role('heading', name='Предпросмотр')).to_be_visible()
    expect(page.get_by_role('button', name='Скачать DOCX')).to_be_enabled()
    return title.removesuffix('.docx')


def test_ui03(page, processed):
    user, path = processed
    calls = []
    page.on('request', lambda req: calls.append(req.url) if req.method == 'POST' else None)
    title = open_report(page, processed)
    for fmt in ['docx', 'pdf', 'docx']:
        with page.expect_download() as save:
            page.get_by_role('button', name='Скачать '+fmt.upper()).click()
        file = save.value
        assert file.suggested_filename == title+'.'+fmt
        expected = user.call('GET', path+'/download', params=dict(user_id=user.uid, format=fmt))
        assert file.path().read_bytes() == expected.content
    assert not [url for url in calls if url.endswith(('/process', '/review', '/export'))]


def test_ui04(page, processed):
    page.set_viewport_size(dict(width=320, height=740))
    open_report(page, processed)
    page.route('**/download?*format=pdf*', lambda r: r.fulfill(status=404, json={'message': 'Нет PDF'}))
    page.get_by_role('button', name='Скачать PDF').click()
    expect(page.get_by_role('alert')).to_contain_text('PDF')
    expect(page.get_by_role('button', name='Скачать DOCX')).to_be_enabled()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def test_ui05(page, owner):
    tid = owner.call('POST', '/users/me/teachers', 201, json={'full_name': 'Преподаватель'}).json()['id']
    owner.call('POST', '/users/me/subjects', 201, json={'name': 'Физика', 'teacher_ids': [tid]})
    login(page, owner)
    page.goto(URL+'/project/new/blank')
    page.get_by_label('Название работы', exact=True).fill('Измерения')
    page.get_by_label('Дисциплина').select_option(label='Физика')
    expect(page.get_by_label('Преподаватель')).to_have_value(tid)
    page.get_by_role('button', name='Создать в редакторе').click()
    page.wait_for_url('**/edit')
    page.reload()
    expect(page.get_by_label('Проверил(а)', exact=True)).to_have_value('Преподаватель')
    expect(page.get_by_label('Дисциплина', exact=True)).to_have_value('Физика')


def test_ui06(page, owner):
    import json
    path = owner.create('Конфликт')
    login(page, owner)
    second = page.context.new_page()
    second.set_default_timeout(8000)
    for tab in (page, second):
        tab.goto(URL+path.replace('/projects/', '/project/')+'/edit')
        tab.locator('.ProseMirror[contenteditable=true]').first.wait_for()
    for tab, text, status in [(page, 'Версия А', 200), (second, 'Версия Б', 409)]:
        with tab.expect_response(lambda r: r.request.method == 'PUT' and '/draft' in r.url) as saved:
            tab.locator('.ProseMirror[contenteditable=true]').first.click()
            tab.keyboard.insert_text(text)
            tab.keyboard.press('Control+s')
        assert saved.value.status == status
    with second.expect_download() as downloaded:
        second.get_by_text('Скачать местную копию JSON').click()
    local = json.loads(downloaded.value.path().read_text(encoding='utf-8'))
    assert 'Версия Б' in str(local)
    remote = str(owner.read(path))
    assert 'Версия А' in remote and 'Версия Б' not in remote


def test_ui07(page, owner):
    login(page, owner)
    page.goto(URL+'/project/new')
    page.locator('input[accept^=".docx"]').set_input_files({
        'name': 'Проверка.docx', 'buffer': word(),
        'mimeType': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    })
    page.get_by_role('button', name='Далее →').click()
    field = page.get_by_text('Факультет *', exact=True).locator('xpath=../input')
    field.fill('Тестовый факультет')
    page.get_by_text('Титульные данные', exact=True).first.click()
    page.goto(URL+'/history')
    page.get_by_role('link', name='Проверка.docx', exact=True).click()
    expect(field).to_have_value('Тестовый факультет')


def test_ui08(page, owner):
    owner.create('Личный проект')
    login(page, owner)
    page.reload()
    link = page.get_by_role('link', name='Личный проект', exact=True)
    expect(link).to_be_visible()
    page.get_by_label('Меню аккаунта').click()
    page.get_by_role('button', name='Выйти').click()
    expect(link).to_have_count(0)
    page.goto(URL+'/history')
    expect(page.locator('#password')).to_be_visible()
    expect(link).to_have_count(0)


def test_ui09(page, owner):
    page.goto(URL+'/login?start=history')
    page.locator('#email').fill(owner.login['email'])
    page.locator('#password').fill('bad-value')
    page.locator('button[type=submit]').click()
    expect(page.get_by_role('alert')).to_contain_text('Неверный')
    page.locator('#password').fill(owner.login['password'])
    page.locator('button[type=submit]').click()
    page.wait_for_url(URL+'/history')
    expect(page.get_by_label('Меню аккаунта')).to_be_visible()


def test_ui10(page, owner, other):
    owner.create('Первый отчёт')
    other.create('Второй отчёт')
    login(page, owner)
    expect(page.get_by_role('link', name='Первый отчёт', exact=True)).to_be_visible()
    page.get_by_label('Меню аккаунта').click()
    page.get_by_role('button', name='Выйти').click()
    login(page, other)
    expect(page.get_by_role('link', name='Второй отчёт', exact=True)).to_be_visible()
    expect(page.get_by_role('link', name='Первый отчёт', exact=True)).to_have_count(0)


@pytest.mark.parametrize('size', [(64, 64), (720, 600)], ids=['small', 'large'])
def test_ui11(page, owner, size):
    login(page, owner)
    page.goto(URL+'/project/new')
    page.locator('input[accept^=".docx"]').set_input_files({
        'name': 'Текст.docx', 'buffer': word(*size),
        'mimeType': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    })
    with page.expect_response('**/projects/upload') as upload, page.expect_response('**/tasks/extract') as extract:
        page.get_by_role('button', name='Далее →').click()
    assert upload.value.status == 200
    assert extract.value.status == 200
    expect(page.get_by_text('При измерении время обработки', exact=False).first).to_be_visible()
    expect(page.get_by_role('button', name='Далее →')).to_be_enabled()


def test_ui12(page, owner):
    from io import BytesIO
    from zipfile import ZipFile

    path = owner.create('Закрытые изображения')
    login(page, owner)
    page.goto(URL+path.replace('/projects/', '/project/')+'/edit')
    page.locator('.ProseMirror[contenteditable=true]').first.click()
    with ZipFile(BytesIO(word(64, 64))) as package:
        picture = package.read(next(n for n in package.namelist() if n.startswith('word/media/')))
    with page.expect_response(lambda r: r.request.method == 'PUT' and '/draft' in r.url) as saved:
        page.locator('input[type=file][accept^=".png"]').set_input_files({
            'name': 'diagram.png', 'mimeType': 'image/png', 'buffer': picture,
        })
    assert saved.value.status == 200
    for attempt in range(2):
        image = page.locator('figure img[alt="diagram.png"]').first
        expect(image).to_be_visible()
        page.wait_for_function('document.querySelector("figure img")?.naturalWidth === 64')
        assert image.get_attribute('src').startswith('blob:')
        if attempt == 0:
            page.reload()
