import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CreateReport } from '@/components/CreateReport';
import { getProjectDraft, updateProjectDraft, type DocumentDraft } from '@/api/client';
import { ReportEditor } from '@/components/ReportEditor';
import { notifyProjectHistoryChanged } from '@/components/ProjectHistoryNav';
import { useAuth } from '@/context/AuthContext';
import { upsertProjectHistory } from '@/lib/projectHistoryStorage';
import { DraftSession, type SaveState } from '@/lib/draftSession';

function remember(userId: string, projectId: string, title: string) {
  try {
    upsertProjectHistory({ userId, projectId, title, filename: 'Без названия', status: 'draft' });
    notifyProjectHistoryChanged();
    return true;
  } catch { return false; }
}

export function BlankReportPage() {
  const { user, authLoading } = useAuth();
  const { projectId } = useParams();
  if (authLoading) return <p>Проверяем вход…</p>;
  if (!user) return <Link to="/login">Войдите, чтобы открыть редактор</Link>;
  if (!projectId) return <CreateReport key={user.userId} userId={user.userId} remember={remember} />;
  return <OpenReport key={user.userId + ':' + projectId} userId={user.userId} projectId={projectId} />;
}

type ProjectProps = { projectId: string; userId: string };

function OpenReport({ userId, projectId }: ProjectProps) {
  const [remote, setRemote] = useState<DocumentDraft>();
  const [error, setError] = useState('');
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let cancelled = false;
    setError('');
    getProjectDraft(projectId, userId).then(({ draft }) => {
      if (!cancelled) setRemote(draft);
    }).catch(err => {
      if (!cancelled) setError(err instanceof Error ? err.message : 'Ошибка загрузки.');
    });
    return () => { cancelled = true; };
  }, [projectId, userId, attempt]);

  if (error) return <div role="alert">{error} <button className="btn-secondary" onClick={() => retry(attempt + 1)}>Повторить</button></div>;
  if (!remote) return <p role="status">Загружаем черновик…</p>;
  return <DraftEditor remote={remote} projectId={projectId} userId={userId} />;
}

function DraftEditor({ remote, projectId, userId }: ProjectProps & { remote: DocumentDraft }) {
  const [snapshot, render] = useState<SaveState>();
  const [session] = useState(() => new DraftSession(
    'oform:draft:' + userId + ':' + projectId, remote,
    draft => updateProjectDraft(projectId, userId, draft.version, draft), render,
  ));
  const [recovered] = useState(session.state.dirty);
  const { draft, dirty, busy, error, conflict, backupFailed } = snapshot ?? session.state;
  const [historyFailed, setHistoryFailed] = useState(false);

  useEffect(() => {
    if (!dirty) setHistoryFailed(!remember(userId, projectId, draft.title_page.lab_title));
  }, [dirty, draft, userId, projectId]);

  useEffect(() => {
    session.schedule();
    const shortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.code === 'KeyS') {
        event.preventDefault();
        void session.save();
      }
    };
    const warn = (event: BeforeUnloadEvent) => {
      if (session.state.dirty && session.state.backupFailed) {
        event.preventDefault();
        event.returnValue = true;
      }
    };
    window.addEventListener('keydown', shortcut);
    window.addEventListener('beforeunload', warn);
    return () => {
      window.removeEventListener('keydown', shortcut);
      window.removeEventListener('beforeunload', warn);
      session.stop();
    };
  }, [session]);

  function downloadLocal() {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([JSON.stringify(draft)], { type: 'application/json' }));
    link.download = projectId + '-draft.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  return <>
    {conflict && <div role="alert" className="relative z-10 mb-6 rounded-xl bg-amber-50 p-3 text-sm">
      На сервере другая версия. Автосохранение остановлено.
      <button className="btn-secondary" onClick={downloadLocal}>Скачать местную копию JSON</button>
      <button className="btn-secondary" onClick={() => {
        if (window.confirm('Отказаться от местных правок и открыть версию с сервера?')) {
          session.clearBackup();
          window.location.reload();
        }
      }}>Открыть серверную версию</button>
    </div>}
    <ReportEditor draft={draft} projectId={projectId} userId={userId} dirty={dirty} busy={busy}
      conflict={conflict} recovered={recovered && dirty}
      warning={backupFailed ? 'Не удалось создать резервную копию. Сохраните изменения перед выходом.'
        : historyFailed ? 'История недоступна. Сохраните ссылку на отчёт.' : ''}
      error={conflict ? '' : error} onSave={session.save} onChange={session.change}
      prepareExport={session.prepareExport} />
  </>;
}
