import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getProfile, updateProfile, type Profile } from '@/api/profile';
import { AcademicLists } from '@/components/AcademicLists';
import { ReportPreferences } from '@/components/ReportPreferences';
import { useAuth } from '@/context/AuthContext';

const sections = ['Личные данные', 'Обучение', 'Преподаватели', 'Дисциплины', 'Оформление отчёта'];
const personal = [
  ['display_name', 'Отображаемое имя', 120],
  ['last_name', 'Фамилия', 100],
  ['first_name', 'Имя', 100],
  ['middle_name', 'Отчество', 100],
  ['avatar_url', 'Ссылка на аватар', 2083],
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
    <div className="mx-auto max-w-5xl">
      <h1 className="mb-6 text-3xl font-bold tracking-tight">Личный кабинет</h1>
      <div className="grid items-start gap-5 md:grid-cols-[15rem_minmax(0,1fr)]">
        <aside className="card-panel min-w-0 p-3">
          <div className="mb-3 flex items-center gap-3 border-b border-line px-2 pb-4 pt-2">
            <div className="relative grid h-12 w-12 shrink-0 place-items-center overflow-hidden rounded-full bg-brand-light text-lg font-bold text-brand-dark">
              {name[0]?.toUpperCase()}
              {profile.avatar_url && <img key={profile.avatar_url} src={profile.avatar_url} referrerPolicy="no-referrer"
                alt="" className="absolute inset-0 h-full w-full object-cover" onError={e => { e.currentTarget.hidden = true; }} />}
            </div>
            <div className="min-w-0">
              <p className="truncate font-semibold">{name}</p>
              <p className="truncate text-xs text-zinc-600" title={profile.email}>{profile.email}</p>
            </div>
          </div>
          <nav aria-label="Разделы кабинета" className="flex flex-wrap gap-1 md:flex-col">
            {sections.map((label, index) => (
              <button key={label} disabled={saving} aria-current={section === index ? 'page' : undefined}
                className="rounded-lg px-3 py-2.5 text-left text-sm font-medium text-zinc-600 hover:bg-canvas aria-[current=page]:bg-brand-light aria-[current=page]:text-brand-dark"
                onClick={() => { setSection(index); setSaved(false); setError(''); }}>{label}</button>
            ))}
          </nav>
        </aside>
        <section className="card-panel min-w-0 p-5 sm:p-7">
          <h2 className="mb-5 text-xl font-semibold">{sections[section]}</h2>
          <AcademicLists section={section} />
          {section !== 2 && section !== 3 && (
            <form key={section} onSubmit={async event => {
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
                      <label key={key} className={`grid gap-1.5 text-sm font-medium ${key === 'university' || key === 'avatar_url' ? 'sm:col-span-2' : ''}`}>
                        {label}
                        <input className="input-field font-normal" name={key} value={draft[key] ?? ''}
                          type={key === 'avatar_url' ? 'url' : key === 'course' ? 'number' : 'text'}
                          min={key === 'course' ? 1 : undefined} max={key === 'course' ? 8 : undefined} maxLength={limit}
                          placeholder={key === 'avatar_url' ? 'https://…' : undefined}
                          pattern={key === 'avatar_url' ? 'https?://.+' : undefined}
                          onChange={e => change({ [key]: !e.target.value ? null : key === 'course' ? Number(e.target.value) : e.target.value })} />
                      </label>
                    ))}
                  </div>
                )}
                {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
                <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-line pt-5">
                  <button disabled={!dirty} className="btn-primary">{saving ? 'Сохраняем…' : 'Сохранить'}</button>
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
