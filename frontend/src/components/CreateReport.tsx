import { clearWizardSession } from '@/lib/wizardSessionStorage';
import { SectionHeader, SectionIcon } from '@/components/SectionHeader';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { createBlankProject, getProjectDraft, updateProjectDraft } from '@/api/client';
import { getProfile, subjects, teachers, type Profile, type Subject, type Teacher } from '@/api/profile';
import { fillReport, studentName, workTypes } from '@/lib/reportAutofill';

type Props = { userId: string };

export function CreateReport({ userId }: Props) {
  const navigate = useNavigate();
  const [title, setTitle] = useState('');
  const [number, setNumber] = useState('');
  const [profile, setProfile] = useState<Profile>();
  const [courses, setCourses] = useState<Subject[]>([]);
  const [staff, setStaff] = useState<Teacher[]>([]);
  const [subjectId, setSubjectId] = useState('');
  const [discipline, setDiscipline] = useState('');
  const [teacherId, setTeacherId] = useState('');
  const [reviewer, setReviewer] = useState('');
  const [cover, setCover] = useState(true);
  const [loading, setLoading] = useState(true);
  const [warning, setWarning] = useState('');
  const [projectId, setProjectId] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    Promise.allSettled([getProfile(), subjects.list(), teachers.list()]).then(([account, list, people]) => {
      if (!active) return;
      if (account.status === 'fulfilled') {
        setProfile(account.value);
        setCover(account.value.report_settings.title_page);
      }
      if (list.status === 'fulfilled') setCourses(list.value);
      if (people.status === 'fulfilled') setStaff(people.value);
      const missing = [account.status === 'rejected' && 'профиль', list.status === 'rejected' && 'дисциплины',
        people.status === 'rejected' && 'преподаватели'].filter(Boolean);
      if (missing.length) setWarning('Не удалось загрузить ' + missing.join(', ') + '. Данные можно ввести вручную.');
      setLoading(false);
    });
    return () => { active = false; };
  }, []);

  const subject = courses.find(s => s.id === subjectId);
  const linked = staff.filter(t => subject?.teacher_ids.includes(t.id));
  const options = linked.length ? linked : staff;
  const prefs = profile?.report_settings;

  const course = subject?.name ?? (subjectId === 'manual' ? discipline : '');
  const teacher = staff.find(t => t.id === teacherId)?.full_name ?? (teacherId === 'manual' ? reviewer : '');

  function startUpload() {
    if (busy || loading || projectId) return;
    try { clearWizardSession(userId); } catch { /* Storage is optional. */ }
    navigate('/project/new', { state: { report: {
      include_title_page: cover, lab_title: title.trim(), lab_number: number.trim(),
      faculty: profile?.faculty ?? '', department: profile?.department ?? '',
      student_group: profile?.student_group ?? '', student_name: profile ? studentName(profile) : '',
      discipline: course.trim(), reviewer_name: teacher.trim(),
    } } });
  }

  async function startProject() {
    if (busy || loading || !title.trim()) return;
    setBusy(true);
    setError('');
    try {
      let id = projectId;
      if (!id) {
        id = (await createBlankProject(userId, title.trim())).project_id;
        setProjectId(id);
      }
      const { draft } = await getProjectDraft(id, userId);
      // A previous save may have succeeded even if its response was lost.
      if (draft.version === 1) {
        const filled = fillReport(draft, profile, course, teacher, cover, number);
        await updateProjectDraft(id, userId, draft.version, filled);
      }
      navigate('/project/' + id + '/edit', { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось создать отчёт.');
      setBusy(false);
    }
  }

  return (
    <div className="section-page max-w-3xl">
      <SectionHeader section="new" title="Новый отчёт">
        Загрузите готовую работу для оформления или откройте редактор, чтобы написать отчёт с нуля.
      </SectionHeader>
      <form className="card-panel section-panel" onSubmit={e => { e.preventDefault(); startUpload(); }}>
        <h2 className="panel-title"><SectionIcon name="new" />Сведения о работе</h2>
        <fieldset disabled={busy || !!projectId} className="mt-5 grid min-w-0 gap-4 text-sm font-medium sm:grid-cols-3">
          <label className="grid gap-1.5 sm:col-span-2">Название работы
            <input className="input-field" value={title} onChange={e => setTitle(e.target.value)}
              placeholder="Исследование алгоритмов сортировки" />
          </label>
          <label className="grid gap-1.5">Номер работы
            <input className="input-field" value={number} placeholder="Например, 3" onChange={e => setNumber(e.target.value)} />
          </label>
        </fieldset>
        {loading ? <p role="status" className="mt-5 text-sm">Загружаем данные кабинета…</p> : (
          <fieldset disabled={busy || !!projectId} className="mt-5 min-w-0 space-y-4 text-sm">
            {warning && <p role="alert" className="text-amber-800">{warning}</p>}
            {profile && prefs && (
              <div className="profile-summary space-y-1.5 [overflow-wrap:anywhere]">
                <div className="flex flex-wrap justify-between gap-2">
                  <strong>{workTypes[prefs.work_type]}</strong>
                  <Link to="/profile" className="inline-flex items-center gap-1 font-medium text-brand hover:underline">Личный кабинет <SectionIcon name="arrow" size={15} /></Link>
                </div>
                <p>{[studentName(profile), profile.student_group, profile.department].filter(Boolean).join(' · ') || 'ФИО и группу можно указать на титульном листе.'}</p>
                <p className="text-zinc-600">{prefs.font_family}, {prefs.font_size_pt} пт · Интервал {prefs.line_spacing.toLocaleString('ru-RU')}</p>
              </div>
            )}
            <label className="grid gap-1.5 font-medium">Дисциплина
              <select className="input-field" value={subjectId} onChange={e => {
                const id = e.target.value;
                setSubjectId(id);
                const ids = courses.find(s => s.id === id)?.teacher_ids ?? [];
                const matches = staff.filter(t => ids.includes(t.id));
                setTeacherId(matches.length === 1 ? matches[0].id : '');
                setReviewer('');
              }}>
                <option value="">Не выбрана</option>
                {courses.map(s => <option value={s.id} key={s.id}>{s.name}</option>)}
                <option value="manual">Ввести вручную</option>
              </select>
            </label>
            {subjectId === 'manual' && <input className="input-field" aria-label="Название дисциплины"
              placeholder="Название дисциплины" value={discipline} onChange={e => setDiscipline(e.target.value)} />}
            <label className="grid gap-1.5 font-medium">Преподаватель
              <select className="input-field" value={teacherId} onChange={e => setTeacherId(e.target.value)}>
                <option value="">Не выбран</option>
                {options.map(t => <option key={t.id} value={t.id}>{[t.full_name, t.position, t.department].filter(Boolean).join(' · ')}</option>)}
                <option value="manual">Ввести вручную</option>
              </select>
            </label>
            {teacherId === 'manual' && <input className="input-field" aria-label="ФИО преподавателя"
              placeholder="ФИО преподавателя" value={reviewer} onChange={e => setReviewer(e.target.value)} />}
            <label className="flex cursor-pointer items-center gap-2.5 font-medium">
              <input type="checkbox" className="h-4 w-4 accent-brand" checked={cover} onChange={e => setCover(e.target.checked)} />
              Добавить титульный лист, если его нет
            </label>
          </fieldset>
        )}
        {error && <p role="alert" className="mt-4 text-sm text-red-700">{error} {projectId &&
          <Link className="underline" to={'/project/' + projectId + '/edit'}>Открыть созданный черновик</Link>}</p>}
        <div className="panel-actions">
          <Link className="btn-secondary" to="/">На главную</Link>
          <button type="button" className="btn-secondary" disabled={busy || loading || !title.trim()}
            onClick={() => void startProject()} title={title.trim() ? undefined : 'Введите название работы'}>
            {busy ? 'Создаём отчёт…' : projectId ? 'Повторить заполнение' : 'Создать в редакторе'}
          </button>
          <button type="submit" className="btn-primary" disabled={busy || loading || !!projectId}>
            Загрузить DOCX и оформить
            <SectionIcon name="arrow" />
          </button>
        </div>
      </form>
    </div>
  );
}
