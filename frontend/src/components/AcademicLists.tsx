import { useEffect, useState } from 'react';
import { subjects, teachers, type Subject, type Teacher } from '@/api/profile';

const emptyTeacher: Teacher = { id: '', full_name: '', department: null, position: null };
const emptySubject: Subject = { id: '', name: '', teacher_ids: [] };

type Props = { section: number };

export function AcademicLists({ section }: Props) {
  const [staff, setStaff] = useState<Teacher[]>([]);
  const [courses, setCourses] = useState<Subject[]>([]);
  const [teacher, setTeacher] = useState<Teacher | null>(null);
  const [subject, setSubject] = useState<Subject | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [ready, setReady] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const active = section === 2 || section === 3;
  const isStaff = section === 2;
  const editing = isStaff ? teacher : subject;

  useEffect(() => {
    if (!active || ready) return;
    let live = true;
    setError('');
    Promise.all([teachers.list(), subjects.list()]).then(([people, items]) => {
      if (!live) return;
      setStaff(people);
      setCourses(items);
      setReady(true);
    }).catch(e => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [active, ready, attempt]);

  if (!active) return null;

  async function run(action: () => Promise<void>) {
    setPending(true);
    setError('');
    try { await action(); }
    catch (e) { setError(e instanceof Error ? e.message : 'Не удалось сохранить данные.'); }
    finally { setPending(false); }
  }

  async function save() {
    if (isStaff && teacher) {
      const result = await teachers.save(teacher);
      setStaff(items => [...items.filter(t => t.id !== result.id), result]);
      setTeacher(null);
    } else if (!isStaff && subject) {
      const result = await subjects.save(subject);
      setCourses(items => [...items.filter(s => s.id !== result.id), result]);
      setSubject(null);
    }
  }

  async function remove(item: Teacher | Subject) {
    if ('full_name' in item) {
      await teachers.remove(item.id);
      setStaff(items => items.filter(t => t.id !== item.id));
      const detach = (s: Subject) => ({ ...s, teacher_ids: s.teacher_ids.filter(id => id !== item.id) });
      setCourses(items => items.map(detach));
      setSubject(current => current && detach(current));
    } else {
      await subjects.remove(item.id);
      setCourses(items => items.filter(s => s.id !== item.id));
    }
  }

  const rows = isStaff ? staff : courses;
  return (
    <fieldset disabled={pending} className="min-w-0 space-y-4">
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      {!ready ? (error ? <button className="btn-secondary" onClick={() => setAttempt(attempt + 1)}>Повторить</button>
        : <p role="status">Загружаем справочники…</p>) : editing ? (
        <form className="space-y-4" onSubmit={event => { event.preventDefault(); void run(save); }}>
          {'full_name' in editing ? (
            <>
              <label className="grid gap-1 text-sm">ФИО преподавателя
                <input className="input-field" required pattern=".*\S.*" maxLength={300} value={editing.full_name}
                  onChange={e => setTeacher({ ...editing, full_name: e.target.value })} />
              </label>
              <label className="grid gap-1 text-sm">Должность
                <input className="input-field" maxLength={150} value={editing.position ?? ''}
                  onChange={e => setTeacher({ ...editing, position: e.target.value || null })} />
              </label>
              <label className="grid gap-1 text-sm">Кафедра
                <input className="input-field" maxLength={255} value={editing.department ?? ''}
                  onChange={e => setTeacher({ ...editing, department: e.target.value || null })} />
              </label>
            </>
          ) : (
            <>
              <label className="grid gap-1 text-sm">Название дисциплины
                <input className="input-field" required pattern=".*\S.*" maxLength={255} value={editing.name}
                  onChange={e => setSubject({ ...editing, name: e.target.value })} />
              </label>
              <fieldset className="min-w-0 space-y-2 text-sm">
                <legend className="font-medium">Преподаватели</legend>
                {!staff.length && <p className="text-zinc-600">Добавьте преподавателей в соседнем разделе или сохраните дисциплину без них.</p>}
                {staff.map(t => {
                  const checked = editing.teacher_ids.includes(t.id);
                  return (
                    <label className="flex items-center gap-2" key={t.id}>
                      <input type="checkbox" className="h-4 w-4 shrink-0 accent-brand" checked={checked}
                        disabled={!checked && editing.teacher_ids.length >= 100}
                        onChange={() => setSubject({ ...editing, teacher_ids: checked
                          ? editing.teacher_ids.filter(id => id !== t.id) : [...editing.teacher_ids, t.id] })} />
                      <span className="break-words [overflow-wrap:anywhere]">{[t.full_name, t.department].filter(Boolean).join(' · ')}</span>
                    </label>
                  );
                })}
              </fieldset>
            </>
          )}
          <div className="flex flex-wrap gap-2">
            <button className="btn-primary">{pending ? 'Сохраняем…' : 'Сохранить'}</button>
            <button type="button" className="btn-secondary" onClick={() => {
              setError('');
              if (isStaff) setTeacher(null);
              else setSubject(null);
            }}>Отменить</button>
          </div>
        </form>
      ) : (
        <>
          <button className="btn-primary" onClick={() => {
            if (isStaff) setTeacher(emptyTeacher);
            else setSubject(emptySubject);
          }}>{isStaff ? 'Добавить преподавателя' : 'Добавить дисциплину'}</button>
          {!rows.length && <p className="card-panel-muted">{isStaff
            ? 'Здесь можно сохранить ФИО, должность и кафедру преподавателя.'
            : 'Добавьте дисциплину и выберите, кто её ведёт.'}</p>}
          <ul className="divide-y divide-line">
            {rows.map(item => {
              const person = 'full_name' in item;
              const title = person ? item.full_name : item.name;
              const detail = person ? [item.position, item.department].filter(Boolean).join(' · ') :
                staff.filter(t => item.teacher_ids.includes(t.id)).map(t => t.full_name).join(', ');
              return (
                <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-4">
                  <div className="min-w-0 [overflow-wrap:anywhere]">
                    <p className="font-medium">{title}</p>
                    <p className="text-sm text-zinc-600">{detail}</p>
                  </div>
                  <div className="flex gap-4 text-sm">
                    <button className="py-2 font-medium text-brand" onClick={() => {
                      if (person) setTeacher(item);
                      else setSubject(item);
                    }}>Изменить</button>
                    <button className="py-2 text-red-700" onClick={() => {
                      const note = person ? ' Преподаватель также исчезнет из всех дисциплин.' : '';
                      if (window.confirm('Удалить «' + title + '»?' + note)) void run(() => remove(item));
                    }}>Удалить</button>
                  </div>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </fieldset>
  );
}
