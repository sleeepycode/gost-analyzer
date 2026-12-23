import { useEffect, useRef, useState } from 'react';
import { exportReport, type DocumentDraft } from '@/api/client';

type Props = {
  disabled: boolean;
  defaultContents: boolean;
  layoutIssues: string;
  pageCount: number;
  prepare: () => Promise<DocumentDraft>;
};

type Preview = { url: string; filename: string; version: number };

function download(url: string, filename: string) {
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
}

export function ReportExport({ disabled, defaultContents, prepare, layoutIssues, pageCount }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const request = useRef<AbortController | null>(null);
  const [contents, setContents] = useState(defaultContents);
  const [progress, setProgress] = useState('');
  const [error, setError] = useState('');
  const [preview, setPreview] = useState<Preview>();

  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview.url);
  }, [preview]);

  function reset() {
    request.current?.abort();
    request.current = null;
    setPreview(undefined);
    setError('');
    setProgress('');
  }

  async function run(action: 'docx' | 'pdf' | 'preview') {
    if (request.current || disabled) return;
    if (action === 'pdf' && preview) {
      download(preview.url, preview.filename);
      return;
    }
    const controller = new AbortController();
    request.current = controller;
    setError('');
    setProgress('Сохраняем изменения…');
    try {
      const draft = await prepare();
      if (controller.signal.aborted) return;
      const format = action === 'preview' ? 'pdf' : action;
      setProgress(format === 'pdf' ? 'Формируем PDF…' : 'Формируем документ Word…');
      const { blob, filename } = await exportReport(draft, format, contents, controller.signal);
      if (controller.signal.aborted) return;
      const url = URL.createObjectURL(blob);
      if (action === 'preview') {
        setPreview({ url, filename, version: draft.version });
      } else {
        download(url, filename);
        window.setTimeout(() => URL.revokeObjectURL(url), 30000);
        dialog.current?.close();
      }
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err instanceof Error ? err.message : 'Не удалось сформировать документ.');
      }
    } finally {
      if (request.current === controller) {
        request.current = null;
        setProgress('');
      }
    }
  }

  return <>
    <button className="btn-primary" disabled={disabled} aria-haspopup="dialog"
      onClick={() => dialog.current?.showModal()}>Экспорт</button>
    <dialog ref={dialog} onClose={reset} aria-labelledby="export-heading"
      className={'m-auto max-h-[92dvh] w-[94vw] rounded-2xl bg-surface p-5 text-zinc-900 shadow-xl backdrop:bg-zinc-950/50 ' +
        (preview ? 'max-w-5xl' : 'max-w-lg')}>
      <div className="mb-4 flex items-center justify-between gap-4">
        <h2 id="export-heading" className="text-xl font-semibold">
          {preview ? 'Предпросмотр PDF · версия ' + preview.version : 'Экспорт отчёта'}
        </h2>
        <button className="rounded-lg px-3 py-1 text-xl hover:bg-zinc-100" aria-label="Закрыть экспорт"
          onClick={() => dialog.current?.close()}>×</button>
      </div>
      {layoutIssues && <p className="mb-3 text-sm text-amber-800">
        Проверьте параметры ГОСТ 7.32-2017 — {layoutIssues}. Изменить их можно в настройках редактора.
      </p>}
      {!contents && pageCount > 10 && <p className="mb-3 text-sm text-amber-800">
        По оценке редактора в отчёте больше 10 страниц. Для отчёта о НИР добавьте содержание.
      </p>}
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" className="h-4 w-4 accent-brand" checked={contents} disabled={!!progress}
          onChange={event => {
            setContents(event.target.checked);
            setPreview(undefined);
            setError('');
          }} />
        Добавить содержание
      </label>
      {preview ? <iframe className="mt-4 h-[60dvh] w-full rounded-lg border"
        title="Предпросмотр отчёта" src={preview.url} /> :
        <p className="mt-3 text-sm text-zinc-600">Перед экспортом редактор сохранит последние изменения.</p>}
      {progress && <p className="mt-3 text-sm text-brand-dark" role="status">{progress}</p>}
      {error && <p className="mt-3 text-sm text-red-700" role="alert">{error}</p>}
      <fieldset disabled={disabled || !!progress} className="mt-5 flex flex-wrap gap-2">
        {!preview && <button className="btn-secondary w-full" onClick={() => run('preview')}>Предпросмотр PDF</button>}
        <button className="btn-primary flex-1 whitespace-nowrap" onClick={() => run('docx')}>Скачать DOCX</button>
        <button className="btn-primary flex-1 whitespace-nowrap" onClick={() => run('pdf')}>Скачать PDF</button>
      </fieldset>
    </dialog>
  </>;
}
