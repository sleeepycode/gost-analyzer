import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { apiFetch, getApiBase } from '@/api/client';

type Status = { status: string; model: string; label: string };
const initial = { status: 'checking', model: '', label: 'Проверяем ИИ…' };
const AiContext = createContext<Status | null>(null);

export function AiProvider({ enabled, children }: { enabled: boolean; children: ReactNode }) {
  const [ai, setAi] = useState(initial);

  useEffect(() => {
    if (!enabled) return;
    let disposed = false;
    let timer: number;
    let controller: AbortController;

    async function refresh() {
      controller = new AbortController();
      const timeout = window.setTimeout(() => controller.abort(), 10000);
      let next = { status: 'unavailable', model: '', label: 'ИИ недоступен' };
      try {
        const response = await apiFetch(getApiBase() + '/health/ai', {
          signal: controller.signal, cache: 'no-store',
        });
        if (response.ok) {
          const data = await response.json();
          if (typeof data?.label === 'string' && typeof data.model === 'string') next = data;
        }
      } catch {
        // При потере связи продолжаем проверять доступность в фоне.
      } finally {
        window.clearTimeout(timeout);
      }
      if (disposed) return;
      setAi(next);
      timer = window.setTimeout(refresh, next.status === 'ready' ? 30000 : 5000);
    }

    void refresh();
    return () => {
      disposed = true;
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [enabled]);

  return <AiContext.Provider value={enabled ? ai : null}>{children}</AiContext.Provider>;
}

export function AiStatus({ details = false }: { details?: boolean }) {
  const ai = useContext(AiContext);
  if (!ai) return null;
  const waiting = ['checking', 'downloading'].includes(ai.status);
  const color = ai.status === 'ready' ? 'bg-emerald-500'
    : waiting ? 'bg-amber-500 motion-safe:animate-pulse'
    : ai.status === 'disabled' ? 'bg-zinc-400' : 'bg-red-500';

  return (
    <span role="status" title={ai.model} className="inline-flex items-center gap-2 text-xs font-medium">
      <span aria-hidden="true" className={'h-2 w-2 shrink-0 rounded-full ' + color} />
      {ai.label}
      {details && ai.model && <span className="break-all opacity-75">{ai.model}</span>}
    </span>
  );
}
