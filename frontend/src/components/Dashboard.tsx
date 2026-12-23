import { SectionHeader, SectionIcon } from '@/components/SectionHeader';
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { deleteProject, processing, projectLink, renameProject, statuses, type Project } from '@/api/projects';
import { useProjects } from '@/lib/useProjects';
import { clearWizardSession } from '@/lib/wizardSessionStorage';

const colors = {
  draft: 'bg-violet-50 text-violet-800', ready: 'bg-teal-50 text-teal-800',
  processing: 'bg-amber-50 text-amber-800', analyzing: 'bg-amber-50 text-amber-800',
  uploaded: 'bg-blue-50 text-blue-800', error: 'bg-red-50 text-red-800',
};
const date = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const limit = 10;
const defaults = { q: '', status: '', source_type: '', sort: 'updated_at:desc', offset: 0 };
type Action = { project: Project; mode: 'rename' | 'delete' };

function ProjectDialog({ action, close, done }: {
  action: Action; close: () => void; done: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const { project, mode } = action;
  const removing = mode === 'delete';
  const [title, setTitle] = useState(project.title);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    dialog.querySelector('input')?.select();
    return () => dialog.close();
  }, []);

  async function submit() {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      if (removing) await deleteProject(project.project_id);
      else await renameProject(project.project_id, title.trim());
      done();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось изменить проект.');
      setBusy(false);
    }
  }

  return (
    <dialog ref={ref} aria-labelledby="dialog-title" className="w-[min(92vw,28rem)] rounded-2xl bg-surface p-6 text-ink shadow-xl backdrop:bg-black/40"
      onCancel={e => { e.preventDefault(); if (!busy) close(); }}>
      <form className="space-y-4" onSubmit={e => { e.preventDefault(); void submit(); }}>
        <h2 id="dialog-title" className="text-xl font-semibold">{removing ? 'Удалить проект?' : 'Переименовать проект'}</h2>
        {removing ? (
          <p className="text-sm leading-6 text-zinc-700 [overflow-wrap:anywhere]">
            «{project.title}» и связанные файлы будут удалены без возможности восстановления.
          </p>
        ) : (
          <label className="grid gap-2 text-sm">Название проекта
            <input required className="input-field" maxLength={255} value={title} disabled={busy}
              onChange={e => setTitle(e.target.value)} />
            <span className="text-zinc-600">Тема на титульном листе останется прежней.</span>
          </label>
        )}
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <div className="flex flex-wrap justify-end gap-2">
          <button type="button" className="btn-secondary" disabled={busy} onClick={close}>Отмена</button>
          <button className={removing ? 'btn-primary bg-red-700 hover:bg-red-800' : 'btn-primary'}
            disabled={busy || (!removing && (!title.trim() || title.trim() === project.title))}>
            {busy ? 'Подождите…' : removing ? 'Удалить' : 'Сохранить'}
          </button>
        </div>
      </form>
    </dialog>
  );
}

function ProjectRow({ project, act }: { project: Project; act: (action: Action) => void }) {
  const blank = project.source_type === 'blank';
  const locked = processing(project);
  const actions = [
    { mode: 'rename', label: 'Переименовать', path: 'm15 5 4 4M4 20l5-1L21 7a2.8 2.8 0 0 0-4-4L5 15z' },
    { mode: 'delete', label: 'Удалить', path: 'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7' },
  ] as const;
  return (
    <li className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 px-4 py-4 transition-colors hover:bg-violet-50/40 sm:px-6 md:grid-cols-[minmax(0,1fr)_7rem_11rem_5.5rem]">
      <div className="col-span-2 flex min-w-0 items-center gap-3 md:col-span-1">
        <span aria-hidden="true" className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${blank ? colors.draft : colors.uploaded}`}>
          <svg width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" viewBox="0 0 24 24">
            <path d="M5 3h9l5 5v13H5zM14 3v6h5" />
            <path d={blank ? 'M8 13h8m-8 4h6' : 'm8 12 2 6 2-5 2 5 2-6'} />
          </svg>
        </span>
        <div className="min-w-0">
          {locked ? <p className="truncate font-medium">{project.title}</p> :
            <Link to={projectLink(project)} state={{ title: project.title }}
              className="block truncate font-semibold hover:text-brand" title={project.title}>{project.title}</Link>}
          <p className="truncate text-xs text-zinc-500">{blank ? 'Редактор' : project.source_filename && project.source_filename !== project.title ? project.source_filename : 'Документ Word'}</p>
        </div>
      </div>
      <span className={`w-fit rounded-full px-2.5 py-1 text-xs font-medium ${colors[project.status]}`}>{statuses[project.status]}</span>
      <time dateTime={project.updated_at} className="row-start-3 whitespace-nowrap text-xs text-zinc-600 md:row-auto md:text-sm">
        {date.format(new Date(project.updated_at))}
      </time>
      <div className="row-span-2 flex justify-end md:row-auto">
        {actions.map(({ mode, label, path }) => (
          <button key={mode} title={label} aria-label={label + ' «' + project.title + '»'} disabled={locked && mode === 'delete'}
            onClick={() => act({ project, mode })}
            className={`grid h-10 w-10 place-items-center rounded-lg text-zinc-500 disabled:opacity-40 ${mode === 'delete' ? 'hover:bg-red-50 hover:text-red-700' : 'hover:bg-brand-light hover:text-brand'}`}>
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d={path} />
            </svg>
          </button>
        ))}
      </div>
    </li>
  );
}

export function Dashboard({ userId }: { userId: string }) {
  const [filters, setFilters] = useState(defaults);
  const [action, setAction] = useState<Action>();
  const [notice, setNotice] = useState('');
  const [sort, order] = filters.sort.split(':');
  const params = new URLSearchParams({ sort, order, offset: String(filters.offset), limit: String(limit) });
  if (filters.q.trim()) params.set('q', filters.q.trim());
  if (filters.status) params.set('status', filters.status);
  if (filters.source_type) params.set('source_type', filters.source_type);
  const { page, error, reload } = useProjects(params.toString());
  const filtered = !!(filters.status || filters.q.trim() || filters.source_type);

  function filter(change: Partial<typeof defaults>) {
    setFilters(current => ({ ...current, offset: 0, ...change }));
    setNotice('');
  }

  useEffect(() => {
    if (page && page.offset && !page.items.length) {
      setFilters(previous => ({ ...previous, offset: Math.max(0, Math.ceil(page.total / limit) - 1) * limit }));
    }
  }, [page]);

  function done({ project, mode }: Action) {
    setAction(undefined);
    setNotice(mode === 'delete' ? 'Проект удалён' : 'Название сохранено');
    if (mode === 'delete') {
      try {
        localStorage.removeItem('oform:draft:' + userId + ':' + project.project_id);
        clearWizardSession(userId, project.project_id);
      } catch {
        setNotice('Проект удалён с сервера. Не удалось очистить локальную копию.');
      }
    }
    reload();
  }

  return (
    <section className="section-page max-w-6xl">
      <SectionHeader section="history" title="История отчётов">
        Здесь хранятся черновики и готовые работы. Откройте отчёт, чтобы продолжить с места остановки.
      </SectionHeader>
      <div className="card-panel history-panel">
        <div className="history-actions">
          <h2 className="panel-title"><SectionIcon name="subjects" />Мои работы</h2>
          <Link className="btn-secondary" to="/project/new" onClick={() => { try { clearWizardSession(userId); } catch { /* Storage is optional. */ } }}><SectionIcon name="upload" />Загрузить DOCX</Link>
          <Link className="btn-primary" to="/project/new/blank"><span aria-hidden="true">＋</span>Создать отчёт</Link>
        </div>
        <div className="grid gap-3 px-5 pb-5 sm:grid-cols-2 lg:grid-cols-[minmax(0,1fr)_11rem_11rem_13rem]">
          <label className="relative">
            <svg className="absolute left-3 top-3 text-zinc-400" width="18" height="18" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <circle cx="10" cy="10" r="7" /><path d="m15 15 6 6" />
            </svg>
            <input type="search" maxLength={255} aria-label="Поиск проектов" placeholder="Название или файл"
              className="input-field pl-10" value={filters.q} onChange={e => filter({ q: e.target.value })} />
          </label>
          <select className="input-field" aria-label="Статус" value={filters.status} onChange={e => filter({ status: e.target.value })}>
            <option value="">Все статусы</option>
            {Object.entries(statuses).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
          </select>
          <select className="input-field" aria-label="Источник" value={filters.source_type} onChange={e => filter({ source_type: e.target.value })}>
            <option value="">Все источники</option><option value="blank">Редактор</option><option value="docx">DOCX</option>
          </select>
          <select className="input-field" aria-label="Сортировка" value={filters.sort} onChange={e => filter({ sort: e.target.value })}>
            <option value="updated_at:desc">Недавно изменённые</option>
            <option value="created_at:desc">Сначала новые</option><option value="created_at:asc">Сначала старые</option>
            <option value="title:asc">По алфавиту</option>
          </select>
        </div>
        {notice && <p className="px-5 pb-3 text-sm text-teal-700" role="status">{notice}</p>}
        {error ? <div role="alert" className="space-y-3 p-6"><p>{error}</p><button className="btn-secondary" onClick={reload}>Повторить</button></div>
          : !page ? <p className="p-8 text-center text-sm text-zinc-600" role="status">Загружаем проекты…</p>
          : !page.items.length ? (
            <div className="space-y-3 border-t border-line px-5 py-16 text-center">
              <span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-brand-light text-brand"><SectionIcon name="history" size={26} /></span>
              <h2 className="text-lg font-semibold">{filtered ? 'Проекты не найдены' : 'Здесь появятся ваши работы'}</h2>
              {filtered ? <button className="btn-secondary" onClick={() => filter(defaults)}>Сбросить фильтры</button>
                : <p className="text-sm text-zinc-600">Создайте первый отчёт в редакторе или загрузите документ Word.</p>}
            </div>
          ) : (
            <>
              <div className="hidden grid-cols-[minmax(0,1fr)_7rem_11rem_5.5rem] gap-3 border-y border-line bg-canvas px-6 py-3 text-xs font-semibold text-zinc-600 md:grid">
                <span>Название</span><span>Статус</span><span>Изменён</span><span className="text-right">Действия</span>
              </div>
              <ul className="divide-y divide-line">{page.items.map(project => <ProjectRow key={project.project_id} project={project} act={setAction} />)}</ul>
              <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-5 py-3 text-sm text-zinc-600">
                <span>{page.offset + 1}–{page.offset + page.items.length} из {page.total}</span>
                {page.total > limit && <div className="flex gap-2">
                  <button disabled={!page.offset} className="btn-secondary px-3" onClick={() => filter({ offset: page.offset - limit })}>Назад</button>
                  <button disabled={page.offset + limit >= page.total} className="btn-secondary px-3" onClick={() => filter({ offset: page.offset + limit })}>Далее</button>
                </div>}
              </footer>
            </>
          )}
      </div>
      {action && <ProjectDialog action={action} close={() => setAction(undefined)} done={() => done(action)} />}
    </section>
  );
}
