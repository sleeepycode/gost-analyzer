import { SectionHeader } from '@/components/SectionHeader';
import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { downloadProjectBlob, type DownloadFormat } from '@/api/client';
import { triggerBlobDownload } from '@/lib/download';
import { DocxPreview } from '@/components/DocxPreview';
import { useAuth } from '@/context/AuthContext';

export function ProjectPreviewPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { user } = useAuth();
  const { state } = useLocation();

  if (!user) {
    return (
      <div className="card-panel mx-auto max-w-lg p-8 text-center">
        <p className="text-zinc-600">Войдите в аккаунт, чтобы открыть проект.</p>
        <Link className="mt-4 inline-block font-medium text-brand" to="/login">
          Перейти к авторизации
        </Link>
      </div>
    );
  }

  if (!projectId) {
    return (
      <div className="card-panel mx-auto max-w-lg p-8 text-center">
        <p className="text-zinc-600">Проект не указан.</p>
        <Link className="mt-4 inline-block font-medium text-brand" to="/">
          На главную
        </Link>
      </div>
    );
  }

  const heading = typeof state?.title === 'string' ? state.title : 'Проект';

  return (
    <div className="section-page max-w-4xl">
      <SectionHeader section="preview" title={heading}>
        <Link to="/history" className="font-medium text-brand hover:underline">← К истории отчётов</Link>
      </SectionHeader>

      <SavedReport key={user.userId + '/' + projectId} userId={user.userId} projectId={projectId}
        title={typeof state?.title === 'string' ? state.title : ''} />
    </div>
  );
}

function SavedReport({ userId, projectId, title }: { userId: string; projectId: string; title: string }) {
  const [docx, setDocx] = useState<{ blob: Blob; filename: string } | null>(null);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState<DownloadFormat | null>(null);
  const [error, setError] = useState('');
  const active = useRef<AbortController | null>(null);

  useEffect(() => {
    const request = new AbortController();
    active.current = request;
    void downloadProjectBlob(projectId, userId, 'docx', request.signal)
      .then(file => setDocx(file))
      .catch(e => {
        if (!request.signal.aborted) setError(e.message);
      })
      .finally(() => {
        if (!request.signal.aborted) setLoading(false);
      });
    return () => request.abort();
  }, [userId, projectId]);

  async function download(format: DownloadFormat) {
    setDownloading(format);
    setError('');
    try {
      const signal = active.current?.signal;
      const file = format === 'docx' && docx ? docx : await downloadProjectBlob(projectId, userId, format, signal);
      if (signal?.aborted) return;
      if (format === 'docx') setDocx(file);
      const name = title.replace(/\.(docx?|pdf)$/i, '').replace(/[\\/:*?"<>|]/g, '_').trim();
      triggerBlobDownload(file.blob, name ? name + '.' + format : file.filename);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось скачать файл.');
    } finally {
      setDownloading(null);
    }
  }

  return (
    <section className="card-panel p-4 md:p-8">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-zinc-900">Предпросмотр</h2>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn-primary" disabled={loading || !!downloading} onClick={() => download('docx')}>
            {downloading === 'docx' ? 'Загрузка…' : 'Скачать DOCX'}
          </button>
          <button type="button" className="btn-secondary" disabled={!!downloading} onClick={() => download('pdf')}>
            {downloading === 'pdf' ? 'Загрузка…' : 'Скачать PDF'}
          </button>
        </div>
      </div>
      {error && <p role="alert" className="mb-4 rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {loading && <p role="status" className="text-sm text-zinc-500">Загрузка документа…</p>}
      {docx && <DocxPreview blob={docx.blob} />}
    </section>
  );
}
