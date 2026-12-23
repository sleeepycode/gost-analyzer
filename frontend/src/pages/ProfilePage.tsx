import { SectionHeader, SectionIcon } from '@/components/SectionHeader';
import { useEffect, useRef, useState } from 'react';
import { Link, useOutletContext } from 'react-router-dom';
import { avatarSrc, uploadAvatar, getProfile, updateProfile, type Profile } from '@/api/profile';
import { AcademicLists } from '@/components/AcademicLists';
import { ReportPreferences } from '@/components/ReportPreferences';
import { useAuth } from '@/context/AuthContext';

const sectionIcons = ['profile', 'education', 'staff', 'subjects', 'settings'] as const;
const sections = ['Личные данные', 'Обучение', 'Преподаватели', 'Дисциплины', 'Оформление отчёта'];
const personal = [
  ['display_name', 'Отображаемое имя', 120],
  ['last_name', 'Фамилия', 100],
  ['first_name', 'Имя', 100],
  ['middle_name', 'Отчество', 100],
] as const;
const education = [
  ['university', 'Учебное заведение', 500],
  ['faculty', 'Факультет', 255],
  ['department', 'Кафедра', 255],
  ['study_program', 'Направление подготовки', 255],
  ['student_group', 'Группа', 64],
  ['course', 'Курс', 8],
  ['city', 'Город', 120],
] as const;

export function ProfilePage() {
  const { user, authLoading } = useAuth();
  if (authLoading) return <p role="status">Проверяем вход…</p>;
  if (!user) return <Link className="btn-primary" to="/login">Войти в личный кабинет</Link>;
  return <Account key={user.userId} />;
}

function Account() {
  const setAvatar = useOutletContext<(url: string | null) => void>();
  const picker = useRef<HTMLInputElement>(null);
  const [photoError, setPhotoError] = useState('');
  const [uploading, setUploading] = useState(false);

  async function changePhoto(file: File | null) {
    setPhotoError('');
    if (file && file.size > 5 * 1024 * 1024) {
      setPhotoError('Выберите фото размером до 5 МБ.');
      return;
    }
    setUploading(true);
    try {
      const { avatar_url } = file ? await uploadAvatar(file) : await updateProfile({ avatar_url: null });
      setProfile(current => current && { ...current, avatar_url });
      setDraft(current => current && { ...current, avatar_url });
      setAvatar(avatar_url);
    } catch (e) {
      setPhotoError(e instanceof Error ? e.message : 'Не удалось изменить фото.');
    } finally { setUploading(false); }
  }

  const [profile, setProfile] = useState<Profile>();
  const [draft, setDraft] = useState<Profile>();
  const [section, setSection] = useState(0);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    let active = true;
    setError('');
    getProfile().then(data => {
      if (active) { setProfile(data); setDraft(data); }
    }).catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [retry]);

  if (!profile || !draft) return error ? (
    <div className="card-panel mx-auto max-w-lg space-y-4 p-6">
      <p role="alert">{error}</p>
      <button className="btn-secondary" onClick={() => setRetry(retry + 1)}>Повторить</button>
    </div>
  ) : <p role="status">Загружаем профиль…</p>;

  const fields = section === 0 ? personal : education;
  const name = profile.display_name || [profile.first_name, profile.last_name].filter(Boolean).join(' ') || profile.email.split('@')[0];
  const dirty = section === 4 ? draft.report_settings !== profile.report_settings :
    fields.some(([key]) => draft[key] !== profile[key]);

  function change(values: Partial<Profile>) {
    setDraft(current => current && { ...current, ...values });
    setSaved(false);
    setError('');
  }

  return (
    <div className="section-page max-w-5xl">
      <SectionHeader section="profile" title="Личный кабинет">
        Настройте оформление и данные для титульного листа. Они будут подставляться в новые отчёты.
      </SectionHeader>
      <div className="grid items-start gap-5 md:grid-cols-[15rem_minmax(0,1fr)]">
        <aside className="card-panel profile-nav min-w-0 p-3">
          <div className="mb-3 flex items-center gap-3 border-b border-line px-2 pb-4 pt-2">
            <input ref={picker} type="file" hidden accept="image/jpeg,image/png,image/webp"
              onChange={event => {
                const file = event.target.files?.[0];
                event.target.value = '';
                if (file) void changePhoto(file);
              }} />
            <button type="button" aria-label="Изменить аватар" title="Выбрать фото · JPEG, PNG или WebP до 5 МБ"
              disabled={saving || uploading} onClick={() => picker.current?.click()}
              className="group relative grid h-14 w-14 shrink-0 place-items-center rounded-full bg-brand-light text-lg font-bold text-brand-dark hover:ring-2 hover:ring-brand">
              {name[0]?.toUpperCase()}
              {profile.avatar_url && <img key={profile.avatar_url} src={avatarSrc(profile.avatar_url)} referrerPolicy="no-referrer"
                alt="" className="absolute inset-0 h-full w-full rounded-full object-cover" onError={e => { e.currentTarget.hidden = true; }} />}
              <span className="absolute -bottom-1 -right-1 grid h-6 w-6 place-items-center rounded-full border-2 border-white bg-brand text-white group-hover:bg-brand-dark">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true">
                  <path d="M3 7h4l2-3h6l2 3h4v13H3Z" /><circle cx="12" cy="13" r="4" />
                </svg>
              </span>
            </button>
            <div className="min-w-0">
              <p className="truncate font-semibold">{name}</p>
              <p className="truncate text-xs text-zinc-600" title={profile.email}>{profile.email}</p>
              {uploading ? <p role="status" className="text-xs">Сохраняем…</p> : profile.avatar_url &&
                <button className="text-xs text-brand hover:underline" disabled={saving} onClick={() => changePhoto(null)}>Удалить фото</button>}
            </div>
          </div>
          {photoError && <p role="alert" className="mb-3 px-2 text-sm text-red-700">{photoError}</p>}
          <nav aria-label="Разделы кабинета" className="flex flex-wrap gap-1 md:flex-col">
            {sections.map((label, index) => (
              <button key={label} disabled={saving} aria-current={section === index ? 'page' : undefined}
                className="flex items-center gap-2.5 rounded-xl px-3 py-2.5 transition-colors text-left text-sm font-medium text-zinc-600 hover:bg-canvas aria-[current=page]:bg-brand-light aria-[current=page]:text-brand-dark"
                onClick={() => { setSection(index); setSaved(false); setError(''); }}><SectionIcon name={sectionIcons[index]} />{label}</button>
            ))}
          </nav>
        </aside>
        <section className="card-panel section-panel min-w-0">
          <h2 key={`title-${section}`} className="panel-title panel-enter"><SectionIcon name={sectionIcons[section]} />{sections[section]}</h2>
          <AcademicLists section={section} />
          {section !== 2 && section !== 3 && (
            <form className="panel-enter" key={section} onSubmit={async event => {
              event.preventDefault();
              const changes = section === 4 ? { report_settings: draft.report_settings } :
                Object.fromEntries(fields.filter(([key]) => draft[key] !== profile[key]).map(([key]) => [key, draft[key]]));
              setSaving(true);
              setError('');
              try {
                const result = await updateProfile(changes);
                const normalized = Object.fromEntries(Object.keys(changes).map(key => [key, result[key as keyof Profile]]));
                setProfile({ ...profile, ...normalized });
                setDraft({ ...draft, ...normalized });
                setSaved(true);
              } catch (e) {
                setError(e instanceof Error ? e.message : 'Не удалось сохранить данные.');
              } finally { setSaving(false); }
            }}>
              <fieldset disabled={saving} className="min-w-0">
                {section === 4 ? (
                  <ReportPreferences value={draft.report_settings} onChange={report_settings => change({ report_settings })} />
                ) : (
                  <div className="grid gap-4 sm:grid-cols-2">
                    {fields.map(([key, label, limit]) => (
                      <label key={key} className={`grid gap-1.5 text-sm font-medium ${key === 'university' ? 'sm:col-span-2' : ''}`}>
                        {label}
                        <input className="input-field font-normal" name={key} value={draft[key] ?? ''}
                          type={key === 'course' ? 'number' : 'text'}
                          min={key === 'course' ? 1 : undefined} max={key === 'course' ? 8 : undefined} maxLength={limit}
                          onChange={e => change({ [key]: !e.target.value ? null : key === 'course' ? Number(e.target.value) : e.target.value })} />
                      </label>
                    ))}
                  </div>
                )}
                {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
                <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-line pt-5">
                  <button disabled={!dirty || uploading} className="btn-primary">{saving ? 'Сохраняем…' : 'Сохранить'}</button>
                  {dirty && <button type="button" className="btn-secondary" onClick={() => change(section === 4 ?
                    { report_settings: profile.report_settings } : Object.fromEntries(fields.map(([key]) => [key, profile[key]])))}>Отменить</button>}
                  {saved && <span role="status" className="text-sm text-teal-700">Изменения сохранены</span>}
                </div>
              </fieldset>
            </form>
          )}
        </section>
      </div>
    </div>
  );
}
