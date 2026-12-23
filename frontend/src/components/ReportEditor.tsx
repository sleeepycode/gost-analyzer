import { ContentReview } from './ContentReview';
import { applyReview } from '@/lib/applyReview';
import { SectionIcon } from './SectionHeader';
import { ReferenceContext, SourcePanel, targets } from './ReportReferences';
import { useCallback, useRef, useState } from 'react';
import type { Editor, JSONContent } from '@tiptap/react';
import { uploadProjectFile, type DocumentDraft, type DraftTitlePage } from '@/api/client';
import { reportStyle, workTypes } from '@/lib/reportAutofill';
import { Formatting, RichSection, toBlocks } from './RichSection';
import './ReportEditor.css';
import { PictureContext } from './ReportFigure';
import { ReportExport } from './ReportExport';
import { MarginControls, readMargins, usePages } from './ReportPages';

type ReportEditorProps = {
  dirty: boolean;
  busy: boolean;
  conflict: boolean;
  recovered: boolean;
  warning: string;
  error: string;
  onSave: () => void;
  prepareExport: () => Promise<DocumentDraft>;
  draft: DocumentDraft;
  projectId: string;
  userId: string;
  onChange: (draft: DocumentDraft) => void;
};


const labels: Record<keyof DraftTitlePage, string> = {
  faculty: 'Факультет', department: 'Кафедра', lab_number: 'Номер работы',
  lab_title: 'Название работы', discipline: 'Дисциплина', student_group: 'Группа',
  student_name: 'Выполнил(а)', reviewer_name: 'Проверил(а)',
};

export function ReportEditor({ draft, projectId, userId, onChange, dirty, busy, error, onSave, conflict, recovered, warning, prepareExport }: ReportEditorProps) {
  const [reviewEpoch, setReviewEpoch] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');

  const [editors, setEditors] = useState(() => new Map<string, Editor>());
  const [selected, select] = useState(draft.sections[0]?.id ?? '');
  const editor = editors.get(selected);
  const [query, setQuery] = useState('');
  const search = query.trim().toLocaleLowerCase();
  const [outline, toggleOutline] = useState(() => window.innerWidth >= 1024);
  const [details, toggleDetails] = useState(false);
  const [manualZoom, setZoom] = useState<number | null>(null);
  const [guides, setGuides] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const locked = uploading || conflict;
  const { sections, settings, title_page: title } = draft;
  const rich = (settings.richSections ?? {}) as Record<string, JSONContent>;
  const [showSources, setShowSources] = useState(false);
  const links = targets(draft, rich);
  const captions = settings.captionNumbering === true;
  const numbered = settings.sectionNumbering === true;
  let chapter = 0;
  const chapterNumbers = sections.map(({ title }) => {
    const name = title.trim().replace(/^\d+(?:\.\d+)*\.?\s+/, '').replace(/\.$/, '');
    return /^(список исполнителей|реферат|содержание|термины и определения|перечень сокращений и обозначений|введение|заключение|список использованных источников|список литературы|список источников|приложение(?:\s+[а-яa-z0-9])?)$/i.test(name)
      ? 0 : ++chapter;
  });
  const cover = settings.titlePage === true;
  const typography = reportStyle(settings);
  const workType = Object.entries(workTypes).find(([key]) => key === settings.workType)?.[1];
  const margins = readMargins(settings.pageMargins);
  const layoutIssues = [
    (margins.top !== 20 || margins.bottom !== 20 || margins.left !== 30 || margins.right !== 15) && 'поля',
    Number(settings.fontSizePt ?? 14) < 12 && 'кегль меньше 12 пт',
    Number(settings.lineSpacing ?? 1.5) !== 1.5 && 'межстрочный интервал',
    Number(settings.firstLineIndentCm ?? 1.25) !== 1.25 && 'абзацный отступ',
    !numbered && 'нумерация разделов',
    !captions && 'нумерация подписей',
  ].filter(Boolean).join(', ');
  const pages = usePages(cover, margins, manualZoom);
  const { zoom } = pages;
  const index = sections.findIndex(s => s.id === selected);
  const words = sections.flatMap(section => section.blocks)
    .flatMap(block => [block.text, block.caption, ...(block.rows?.flat() ?? [])])
    .join(' ').match(/\S+/g)?.length ?? 0;

  const register = useCallback((id: string, instance: Editor | null) => {
    setEditors(previous => {
      const next = new Map(previous);
      if (instance) next.set(id, instance);
      else next.delete(id);
      return next;
    });
  }, []);

  function jumpHeading(id: string, offset: number) {
    const target = editors.get(id);
    if (!target) return;
    select(id);
    target.commands.focus(offset + 1, { scrollIntoView: false });
    const heading = target.view.nodeDOM(offset);
    if (heading instanceof HTMLElement) heading.scrollIntoView({ block: 'center' });
  }

  function jump(id: string) {
    select(id);
    requestAnimationFrame(() => {
      const area = document.getElementById('report-' + id);
      area?.querySelector<HTMLInputElement | HTMLTextAreaElement>('input, textarea')?.focus({ preventScroll: true });
      area?.querySelector<HTMLInputElement | HTMLTextAreaElement>('input, textarea')?.scrollIntoView({ block: 'center', inline: 'center' });
    });
  }

  function addSection() {
    const id = 'section-' + crypto.randomUUID();
    onChange({ ...draft, sections: [...sections, { id, title: 'Новый раздел', blocks: [] }] });
    jump(id);
  }

  function move(delta: number) {
    const next = [...sections];
    next.splice(index + delta, 0, ...next.splice(index, 1));
    onChange({ ...draft, sections: next });
    jump(selected);
  }

  function remove() {
    if (!window.confirm('Удалить раздел вместе с содержимым?')) return;
    const next = sections.filter(s => s.id !== selected);
    const remaining = { ...rich };
    delete remaining[selected];
    onChange({ ...draft, sections: next, settings: { ...settings, richSections: remaining } });
    jump(next[Math.min(index, next.length - 1)].id);
  }

  function showCover() {
    if (!cover) onChange({ ...draft, settings: { ...settings, titlePage: true } });
    jump('');
  }

  function updateTitle(key: keyof DraftTitlePage, value: string) {
    onChange({ ...draft, title_page: { ...title, [key]: value } });
  }

  async function uploadImage(image: File | undefined) {
    if (!image || !editor) return;
    setUploading(true);
    setUploadError('');
    try {
      if (image.size > 12_000_000) throw new Error('Для экспорта выберите изображение до 12 МБ.');
      const imageId = crypto.randomUUID();
      const filename = imageId + '.' + image.name.split('.').pop();
      const uploaded = await uploadProjectFile(projectId, new File([image], filename, { type: image.type }), userId);
      editor.commands.insertContent({ type: 'figureBlock', attrs: { imageId, caption: image.name } });
      // Include both the inserted block and its uploaded file in one draft update.
      const current = editor.getJSON();
      const images = [...draft.images, { image_id: imageId, filename, path: uploaded.file_path, source: 'editor_upload' }];
      updateContent(selected, current, images);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : 'Не удалось загрузить изображение.');
    } finally {
      setUploading(false);
    }
  }

  function updateContent(id: string, json: JSONContent, images = draft.images) {
    onChange({
      ...draft, images,
      sections: sections.map(s => s.id === id ? { ...s, blocks: toBlocks(s, json) } : s),
      settings: { ...settings, richSections: { ...rich, [id]: json } },
    });
  }

  return (
    <div className="report-workspace">
      <header className="editor-header">
        <span className="editor-mark"><SectionIcon name="new" size={20} /></span>
        <input aria-label="Название работы" className="min-w-0 flex-1 truncate rounded-lg bg-transparent px-2 py-1 text-lg font-semibold focus:bg-surface focus:ring-2 focus:ring-brand"
          disabled={locked} value={draft.title_page.lab_title} placeholder="Название работы"
          onChange={event => updateTitle("lab_title", event.target.value)} />
        <span role="status" className="editor-save-status text-xs text-zinc-600">
          {conflict ? 'Конфликт версий' : uploading ? 'Загрузка…' : busy ? 'Сохранение…'
            : error ? 'Ошибка сохранения' : recovered ? 'Восстановлены местные правки'
            : dirty ? 'Есть изменения' : '✓ Сохранено'}
        </span>
        <button className="btn-secondary" title="Ctrl + S" disabled={locked || busy || !dirty} onClick={onSave}>Сохранить</button>
        <ContentReview projectId={projectId} topic={title.lab_title} prepare={prepareExport}
          disabled={locked || busy} onApply={approval => {
            const next = applyReview(draft, approval);
            onChange(next);
            setReviewEpoch(n => n + 1);
          }} />
        <ReportExport disabled={locked || busy} prepare={prepareExport}
          defaultContents={settings.tableOfContents === true} layoutIssues={layoutIssues} pageCount={pages.total} />
      </header>
      <div className="report-tools">
        <button aria-pressed={outline} onClick={() => toggleOutline(!outline)}>☰ Структура</button>
        <button disabled={locked} onClick={showCover}>{cover ? 'Титульный лист' : '+ Титульный лист'}</button>
        <button disabled={locked} aria-pressed={numbered} onClick={() =>
          onChange({ ...draft, settings: { ...settings, sectionNumbering: !numbered } })}>Нумерация разделов</button>
        <button disabled={locked} aria-pressed={captions} onClick={() =>
          onChange({ ...draft, settings: { ...settings, captionNumbering: !captions } })}>Нумерация подписей</button>
        <button disabled={locked} onClick={addSection}>+ Раздел</button>
        <select aria-label="Активный раздел" value={selected} onChange={e => jump(e.target.value)}>
          {cover && <option value="">Титульный лист</option>}
          {sections.map((s, i) => <option key={s.id} value={s.id}>{numbered && chapterNumbers[i] ? chapterNumbers[i] + ' ' : ''}{s.title || 'Без названия'}</option>)}
        </select>
        <button aria-pressed={showSources} onClick={() => {setShowSources(!showSources); toggleDetails(false);}}>Источники</button>
        <button className="ml-auto" aria-pressed={details} onClick={() => {toggleDetails(!details); setShowSources(false);}}>Поля и сведения</button>
      </div>
      {editor && selected && <fieldset className="report-tools" disabled={locked}
        onMouseDown={event => { if ((event.target as Element).closest('button')) event.preventDefault(); }}>
        <select aria-label="Перекрёстная ссылка" value="" disabled={!links.length}
          onChange={e => editor.chain().focus().insertContent({ type: 'crossReference', attrs: { target: e.target.value } }).run()}>
          <option value="" disabled>Ссылка на…</option>
          {links.map((link, i) => <option key={i} value={link.id}>{link.label} · {link.title}</option>)}
        </select>
        <Formatting editor={editor} defaults={typography} />
        <button onClick={() => editor.chain().focus().setParagraph().run()}>¶ Абзац</button>
        <button onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}>Заголовок</button>
        <button onClick={() => editor.chain().focus().insertTable({ rows: 2, cols: 2, withHeaderRow: false }).run()}>▦ Таблица</button>
        <button onClick={() => file.current?.click()}>▧ Изображение</button>
        <input hidden ref={file} type="file" accept=".png,.jpg,.jpeg" onChange={e => {
          void uploadImage(e.target.files?.[0]);
          e.currentTarget.value = '';
        }} />
        <button onClick={() => editor.chain().focus().insertContent({ type: 'pageBreak' }).run()}>Разрыв</button>
      </fieldset>}
      {warning && <p role="alert" className="bg-amber-50 px-4 py-2 text-sm text-amber-900">{warning}</p>}
      {(error || uploadError) && <p role="alert" className="bg-red-50 px-4 py-2 text-sm text-red-700">{error || uploadError}</p>}
      <div className="report-body">
        {outline && <nav aria-label="Структура отчёта" className="report-side">
          <h2>Структура</h2>
          {cover && <button aria-current={!selected} onClick={() => jump('')}>Титульный лист</button>}
          <input type="search" aria-label="Поиск по структуре" placeholder="Найти заголовок"
            className="mb-2 w-full rounded-lg border px-2 py-2" value={query} onChange={e => setQuery(e.target.value)} />
          {sections.map((s, i) => {
            const headings: { offset: number; label: string }[] = [];
            editors.get(s.id)?.state.doc.forEach((node, offset) => {
              if (node.type.name !== 'heading') return;
              const prefix = numbered && chapterNumbers[i] ? chapterNumbers[i] + '.' + (headings.length + 1) + ' ' : '';
              headings.push({ offset, label: prefix + (node.textContent || 'Без названия') });
            });
            const label = (numbered && chapterNumbers[i] ? chapterNumbers[i] + ' ' : '') + (s.title || 'Без названия');
            const matches = label.toLocaleLowerCase().includes(search);
            const visible = matches ? headings : headings.filter(h => h.label.toLocaleLowerCase().includes(search));
            if (!matches && !visible.length) return null;
            return <div key={s.id} className="outline-entry">
              <button aria-current={selected === s.id} onClick={() => jump(s.id)}>{label}</button>
              {visible.map(h => <button key={h.offset} className="outline-heading"
                onClick={() => jumpHeading(s.id, h.offset)}>{h.label}</button>)}
            </div>;
          })}
          {search && <p className="outline-empty p-2">Заголовки не найдены</p>}
          <fieldset disabled={locked} className="mt-4 border-t pt-2">
            {index >= 0 && !search && <>
              <button disabled={index === 0} onClick={() => move(-1)}>↑ Выше</button>
              <button disabled={index === sections.length - 1} onClick={() => move(1)}>↓ Ниже</button>
              <button disabled={sections.length <= 1} onClick={remove}>Удалить раздел</button>
            </>}
            <button onClick={addSection}>+ Новый раздел</button>
          </fieldset>
        </nav>}
        <div className="report-canvas" ref={pages.canvas}>
          <div className="page-strip" data-guides={guides} style={{ ...pages.style, fontFamily: typography.fontFamily }}>
          {Array.from({ length: pages.total }, (_, i) => (
            <div className="sheet-step" key={i} style={{ top: 'calc(' + i + ' * var(--step))' }} aria-hidden="true">
              <div className="sheet-face">{cover && !i ? null : i + 1}</div>
            </div>
          ))}
          {cover && <fieldset disabled={locked} className="report-paper report-cover" id="report-"
            onFocus={() => select('')}>
            {typeof settings.university === 'string' && settings.university && (
              <p className="mb-3 break-words font-bold">{settings.university}</p>
            )}
            {workType && <p className="mb-3 font-bold">{workType}</p>}
            {(Object.keys(labels) as Array<keyof DraftTitlePage>).map(key => (
              <label key={key} className={'cover-' + key}>
                <span>{labels[key]}</span>
                <input value={title[key]} onChange={e => updateTitle(key, e.target.value)} placeholder="Заполнить" />
              </label>
            ))}
            {typeof settings.city === 'string' && settings.city && <p className="mt-5 break-words">{settings.city}</p>}
          </fieldset>}
          <ReferenceContext.Provider value={links}>
          <PictureContext.Provider value={{ project: projectId, images: draft.images }}>
          <div className={cover ? 'page-flow with-cover' : 'page-flow'} data-captions={captions} data-numbered={numbered} ref={pages.flow} style={typography}>
            {sections.map((section, i) => (
              <section key={section.id} data-structural={!chapterNumbers[i]} id={'report-' + section.id} onFocus={() => select(section.id)}>
                <label className="section-heading" data-title={section.title || 'Название раздела'}>
                  {numbered && !!chapterNumbers[i] && <span aria-hidden="true">{chapterNumbers[i]}</span>}
                  <textarea rows={1} disabled={locked}
                    onKeyDown={e => { if (e.key === 'Enter') e.preventDefault(); }}
                    value={section.title} placeholder="Название раздела" aria-label="Название раздела"
                    onChange={e => onChange({ ...draft, sections: sections.map(s =>
                      s.id === section.id ? { ...s, title: e.target.value.replace(/[\r\n]+/g, ' ') } : s) })} />
                </label>
                <RichSection key={reviewEpoch} section={section} saved={rich[section.id]} locked={locked} register={register}
                  update={json => updateContent(section.id, json)} />
              </section>
            ))}
            {draft.bibliography?.length > 0 && <div className="break-words report-sources">
              <h2 className="my-3 text-center font-bold uppercase">Список использованных источников</h2>
              {draft.bibliography.map((text, i) => <p key={i}>{i + 1}. {text}</p>)}
            </div>}
            <div className="page-end" aria-hidden="true" />
          </div>
          </PictureContext.Provider>
          </ReferenceContext.Provider>
          </div>
        </div>
        {showSources && <aside className="report-side"><fieldset disabled={locked}>
          <SourcePanel draft={draft} change={onChange} />
        </fieldset></aside>}
        {details && <aside className="report-side">
          <h2>О документе</h2>
          {workType && <p>{workType}</p>}
          {typeof settings.studyProgram === 'string' && <p className="break-words">{settings.studyProgram}</p>}
          {typeof settings.course === 'number' && <p>Курс: {settings.course}</p>}
          <p>Разделов: {draft.sections.length}</p>
          <p>Версия черновика: {draft.version}</p>
          <fieldset disabled={locked} className="mt-4 space-y-3 border-t pt-3">
            <legend className="font-medium">Основной текст</legend>
            <button type="button" className="btn-secondary w-full" onClick={() =>
              onChange({ ...draft, settings: { ...settings, pageMargins: readMargins(null),
                fontFamily: 'Times New Roman', fontSizePt: 14, lineSpacing: 1.5, firstLineIndentCm: 1.25,
                sectionNumbering: true, captionNumbering: true } })}>Параметры ГОСТ 7.32</button>
            <label className="block">Шрифт отчёта
              <select className="w-full rounded border p-1" value={typography.fontFamily}
                onChange={e => onChange({ ...draft, settings: { ...settings, fontFamily: e.target.value } })}>
                {['Times New Roman', 'Arial', 'Calibri'].map(font => <option key={font}>{font}</option>)}
              </select>
            </label>
            {([
              ['fontSizePt', 'Размер, пт', parseFloat(typography.fontSize), [10, 12, 14, 16, 18, 20, 24]],
              ['lineSpacing', 'Интервал', typography.lineHeight, [1, 1.15, 1.5, 2, 2.5, 3]],
              ['firstLineIndentCm', 'Отступ, см', parseFloat(typography['--report-indent']), [0, .5, 1, 1.25, 1.5, 2, 2.5, 3, 4, 5]],
            ] as const).map(([key, name, value, options]) =>
              <label key={key} className="flex items-center justify-between">{name}
                <select className="rounded border p-1" value={value}
                  onChange={e => onChange({ ...draft, settings: { ...settings, [key]: Number(e.target.value) } })}>
                  {Array.from(new Set<number>([...options, value])).sort((a, b) => a - b).map(n =>
                    <option key={n} value={n}>{n.toLocaleString('ru-RU')}</option>)}
                </select>
              </label>)}
          </fieldset>
          <MarginControls value={margins} disabled={locked} change={pageMargins =>
            onChange({ ...draft, settings: { ...settings, pageMargins } })} />
          <p className="mt-5 text-zinc-500">Для изменения ширины столбца потяните за его правую границу.</p>
        </aside>}
      </div>
      <footer className="report-tools">
        {pages.paginated ? <>
          <button aria-label="Предыдущая страница" disabled={pages.current === 1} onClick={() => pages.go(pages.current - 1)}>↑</button>
          <span className="tabular-nums">Страница {pages.current} из {pages.total}</span>
          <button aria-label="Следующая страница" disabled={pages.current === pages.total} onClick={() => pages.go(pages.current + 1)}>↓</button>
        </> : <span title="Проверьте разбивку на страницы в предпросмотре PDF">Непрерывный режим</span>}
        <span>Слов в блоках: {words}</span>
        <button className="ml-auto" aria-pressed={guides} onClick={() => setGuides(!guides)}
          title="Показать границы полей A4">Поля A4</button>
        <button aria-pressed={manualZoom === null} onClick={() => setZoom(null)}>По ширине</button>
        <button aria-label="Уменьшить масштаб" disabled={zoom <= 20} onClick={() => setZoom(Math.max(20, zoom - 10))}>−</button>
        <button title="Сбросить масштаб" onClick={() => setZoom(100)}>{zoom}%</button>
        <button aria-label="Увеличить масштаб" disabled={zoom >= 150} onClick={() => setZoom(Math.min(150, zoom + 10))}>+</button>
      </footer>
    </div>
  );
}
