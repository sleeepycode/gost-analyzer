import { apiFetch, getApiBase, parseJsonOrThrow, type ProjectStatusResponse } from './client';

export const statuses = {
  draft: 'Черновик', uploaded: 'Загружен', processing: 'Обработка',
  analyzing: 'Анализ', ready: 'Готов', error: 'Ошибка',
};

export type Project = ProjectStatusResponse & {
  title: string;
  source_type: 'blank' | 'docx';
  status: keyof typeof statuses;
  updated_at: string;
};

export type ProjectPage = { items: Project[]; total: number; offset: number; limit: number };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(getApiBase() + '/projects' + path, { cache: 'no-store', ...init });
  if (response.status === 401) throw new Error('Войдите в аккаунт ещё раз.');
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('Список проектов недоступен. Проверьте подключение к серверу.');
  }
  return parseJsonOrThrow(response) as Promise<T>;
}

export function listProjects(params: URLSearchParams, signal: AbortSignal) {
  return request<ProjectPage>('?' + params, { signal });
}

export function renameProject(id: string, title: string) {
  return request<Project>('/' + encodeURIComponent(id), {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title }),
  });
}

export function deleteProject(id: string) {
  return request('/' + encodeURIComponent(id), { method: 'DELETE' });
}

export function projectLink(project: Project) {
  const base = '/project/' + encodeURIComponent(project.project_id);
  if (project.source_type === 'blank') return base + '/edit';
  return project.status === 'ready' ? base : base + '/resume';
}

export function processing(project: Project) {
  return project.status === 'processing' || project.status === 'analyzing';
}
