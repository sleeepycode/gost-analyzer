import { apiFetch, getApiBase, parseJsonOrThrow } from './client';

export type Preferences = {
  name_format: 'full' | 'initials';
  work_type: 'laboratory' | 'practical' | 'coursework';
  font_family: 'Times New Roman' | 'Arial' | 'Calibri';
  font_size_pt: number;
  line_spacing: number;
  first_line_indent_cm: number;
  page_margins: Record<'top' | 'bottom' | 'left' | 'right', number>;
  title_page: boolean;
  table_of_contents: boolean;
};

export type Profile = {
  user_id: string;
  email: string;
  display_name: string | null;
  first_name: string | null;
  last_name: string | null;
  middle_name: string | null;
  avatar_url: string | null;
  university: string | null;
  faculty: string | null;
  department: string | null;
  study_program: string | null;
  course: number | null;
  student_group: string | null;
  city: string | null;
  report_settings: Preferences;
};

export type Subject = { id: string; name: string; teacher_ids: string[] };
export type Teacher = { id: string; full_name: string; position: string | null; department: string | null };

async function request<T>(path: string, method = 'GET', body?: object): Promise<T> {
  const response = await apiFetch(getApiBase() + '/users/me/' + path, {
    method,
    headers: body && { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    cache: 'no-store',
  });
  if (response.status === 401) throw new Error('Сессия истекла. Войдите в аккаунт ещё раз.');
  if (response.status === 204) return undefined as T;
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('Сервис личного кабинета недоступен. Проверьте подключение к серверу.');
  }
  return parseJsonOrThrow(response) as Promise<T>;
}

export function avatarSrc(url: string) {
  return url.startsWith('/storage/') ? getApiBase() + url : url;
}

export async function uploadAvatar(file: File): Promise<Profile> {
  const body = new FormData();
  body.append('file', file);
  const response = await apiFetch(getApiBase() + '/users/me/avatar', { method: 'POST', body });
  return parseJsonOrThrow(response) as Promise<Profile>;
}

export const getProfile = () => request<Profile>('profile');
export const updateProfile = (changes: Partial<Omit<Profile, 'user_id' | 'email'>>) =>
  request<Profile>('profile', 'PATCH', changes);

function directory<T extends { id: string }>(path: string) {
  return {
    list: () => request<T[]>(path),
    save: ({ id, ...fields }: T) => id
      ? request<T>(path + '/' + encodeURIComponent(id), 'PATCH', fields)
      : request<T>(path, 'POST', fields),
    remove: (id: string) => request<void>(path + '/' + encodeURIComponent(id), 'DELETE'),
  };
}

export const teachers = directory<Teacher>('teachers');
export const subjects = directory<Subject>('subjects');
