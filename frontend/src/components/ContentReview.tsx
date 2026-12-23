import { AiStatus } from './AiStatus';
import { useEffect, useRef, useState } from 'react';
import { apiFetch, getApiBase, parseJsonOrThrow, type DocumentDraft } from '@/api/client';

export type Proposal = {
  target: string;
  title: string;
  original: string;
  reason?: string;
  text: string;
  emptyIndex?: number | null;
};

type Review = {
  revision: string;
  summary: string;
  advice: string[];
  proposals: Proposal[];
  reviewed: number;
  total: number;
  unavailable: string[];
};

export type Approval = { revision: string; changes: Proposal[]; review: Review };

type Props = {
  projectId: string;
  topic: string;
  disabled: boolean;
  prepare?: () => Promise<DocumentDraft>;
  approved?: Approval;
  onApply: (value: Approval) => void;
};

function Spark() {
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.7" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true">
    <path d="M10 3Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 3ZM19 2v6m-3-3h6" />
  </svg>;
}

export function ContentReview({ projectId, topic, disabled, prepare, approved, onApply }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const request = useRef<AbortController>();
  const [review, setReview] = useState<Review>();
  const [selected, setSelected] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => () => request.current?.abort(), []);

  async function run() {
    if (request.current || disabled) return;
    const controller = new AbortController();
    request.current = controller;
    setError('');
    setLoading(true);
    try {
      const draft = await prepare?.();
      if (controller.signal.aborted) return;
      const response = await apiFetch(getApiBase() + '/projects/' + projectId + '/review', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic, version: draft?.version }), signal: controller.signal,
      });
      const result = await parseJsonOrThrow(response) as Review;
      if (!controller.signal.aborted) {
        setReview(result);
        setSelected([]);
      }
    } catch (e) {
      if (!controller.signal.aborted) setError(e instanceof Error ? e.message : 'Не удалось проверить работу.');
    } finally {
      if (request.current === controller) {
        request.current = undefined;
        setLoading(false);
      }
    }
  }

  function open() {
    setError('');
    setReview(approved?.review);
    setSelected(approved?.changes.map(c => c.target) ?? []);
    dialog.current?.showModal();
    if (!approved) void run();
  }

  function close() {
    request.current?.abort();
    request.current = undefined;
    setLoading(false);
    dialog.current?.close();
  }

  const changes = review?.proposals.filter(p => selected.includes(p.target)) ?? [];
  function apply() {
    if (!review) return;
    try {
      onApply({ revision: review.revision, changes, review });
      close();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось применить предложения.');
    }
  }

  return <>
    <button className="btn-secondary review-trigger" type="button" disabled={disabled}
      onClick={open} aria-haspopup="dialog"><Spark />{approved ? 'Изменить выбор' : 'Проверить с ИИ'}</button>
    <dialog ref={dialog} onCancel={close} aria-labelledby="review-title" className="review-dialog">
      <header className="flex items-center justify-between gap-2 border-b border-line p-5">
        <h2 id="review-title" className="panel-title"><Spark />Проверка работы</h2>
        <button type="button" className="rounded-lg px-3 py-1 text-xl hover:bg-zinc-100" aria-label="Закрыть проверку" onClick={close}>×</button>
      </header>
      <section className="min-h-0 space-y-4 overflow-auto p-5 text-sm leading-relaxed">
        <AiStatus details />
        {loading && <div role="status" className="card-panel-muted py-8 text-center">
          <div className="mb-2 font-semibold text-brand">Локальная модель читает отчёт…</div>
          Проверяю текст и готовлю предложения. Можно закрыть окно без изменений.
        </div>}
        {error && <p className="rounded-xl bg-red-50 p-3 text-red-700" role="alert">{error}</p>}
        {!loading && review && <>
          <div className="rounded-2xl bg-violet-50 p-4">
            <p className="mb-2 font-semibold text-brand-dark">Локальная проверка · Ollama</p>
            <p>{review.summary}</p>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-zinc-700">
              {review.advice.map((line, i) => <li key={i}>{line}</li>)}
            </ul>
            {review.reviewed < review.total && <p className="mt-2 text-xs">Проверена выборка из начала и конца работы ({review.reviewed} из {review.total} фрагментов).</p>}
          </div>
          <p className="text-zinc-600">Отметьте нужные изменения. Текст предложений можно отредактировать. Проверьте факты и выводы перед применением.</p>
          {review.proposals.map((p, index) => {
            const checked = selected.includes(p.target);
            return <article key={p.target} className={'rounded-2xl border p-4 transition-colors ' + (checked ? 'border-brand bg-violet-50/40' : 'border-line')}>
              <label className="flex cursor-pointer items-center gap-3 font-semibold">
                <input type="checkbox" className="h-4 w-4 accent-brand" checked={checked}
                  onChange={() => setSelected(checked ? selected.filter(x => x !== p.target) : [...selected, p.target])} />
                {p.original ? p.title : (p.emptyIndex == null ? 'Добавить раздел «' : 'Заполнить раздел «') + p.title + '»'}
              </label>
              {p.reason && <p className="mt-2 text-zinc-600">{p.reason}</p>}
              {p.original && <div className="mt-3 rounded-xl bg-canvas p-3">
                <p className="mb-1 text-xs font-semibold text-zinc-500">Исходный абзац</p>
                <p className="whitespace-pre-wrap break-words">{p.original}</p>
              </div>}
              <label className="mt-3 block text-xs font-semibold text-brand-dark">
                {p.original ? 'Предлагаемая редакция' : 'Черновик раздела'}
                <textarea className="input-field mt-1.5 resize-y font-normal leading-relaxed text-ink"
                  rows={Math.min(10, Math.max(3, Math.ceil(p.text.length / 65) + 1))}
                  maxLength={3000} value={p.text} onChange={event => {
                    const text = event.target.value;
                    setReview({ ...review, proposals: review.proposals.map((item, i) => i === index ? { ...item, text } : item) });
                  }} />
              </label>
            </article>;
          })}
          {!review.proposals.length && <p>Нет предложений для автоматического применения.</p>}
          {!!review.unavailable.length && <p className="text-amber-800">Не удалось подготовить черновики для разделов «{review.unavailable.join('», «')}». Можно повторить проверку.</p>}
        </>}
      </section>
      <footer className="flex flex-wrap items-center justify-end gap-2 border-t border-line p-4">
        {!loading && <button type="button" className="mr-auto px-2 py-2 text-sm text-brand" disabled={disabled} onClick={run}>Проверить заново</button>}
        <button type="button" className="btn-secondary" onClick={close}>Отмена</button>
        {!loading && review && <button type="button" className="btn-primary" onClick={apply}
          disabled={disabled || (!changes.length && !approved) || changes.some(c => !c.text.trim())}>
          {changes.length ? (prepare ? 'Применить' : 'Сохранить выбор') + ' · ' + changes.length : 'Снять выбор'}
        </button>}
      </footer>
    </dialog>
  </>;
}
