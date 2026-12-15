import { useEffect, useState } from 'react';
import { listProjects, processing, type ProjectPage } from '@/api/projects';

export function useProjects(query: string) {
  const [page, setPage] = useState<ProjectPage>();
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams(query);
    let timer: ReturnType<typeof setTimeout>;
    setError('');
    setPage(undefined);
    async function load() {
      try {
        const data = await listProjects(params, controller.signal);
        if (controller.signal.aborted) return;
        setPage(data);
        if (data.items.some(processing)) timer = setTimeout(load, 8000);
      } catch (e) {
        if (!controller.signal.aborted) setError(e instanceof Error ? e.message : 'Не удалось загрузить проекты.');
      }
    }
    timer = setTimeout(load, params.has('q') ? 250 : 0);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [query, revision]);

  return { page, error, reload: () => setRevision(n => n + 1) };
}
