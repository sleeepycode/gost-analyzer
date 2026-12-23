import type { Preferences } from '@/api/profile';

type Props = { value: Preferences; onChange: (value: Preferences) => void };

const margins = [['left', 'Левое'], ['right', 'Правое'], ['top', 'Верхнее'], ['bottom', 'Нижнее']] as const;
const field = 'grid min-w-0 gap-1.5 text-sm font-medium';

export function ReportPreferences({ value, onChange }: Props) {
  function change(patch: Partial<Preferences>) {
    onChange({ ...value, ...patch });
  }

  return (
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className={field}>Тип работы
          <select className="input-field" value={value.work_type}
            onChange={e => change({ work_type: e.target.value as Preferences['work_type'] })}>
            <option value="laboratory">Лабораторная</option>
            <option value="practical">Практическая</option>
            <option value="coursework">Курсовая</option>
          </select>
        </label>
        <label className={field}>Формат имени
          <select className="input-field" value={value.name_format}
            onChange={e => change({ name_format: e.target.value as Preferences['name_format'] })}>
            <option value="full">Полное ФИО</option>
            <option value="initials">Фамилия и инициалы</option>
          </select>
        </label>
        <label className={field}>Шрифт
          <select className="input-field" value={value.font_family}
            onChange={e => change({ font_family: e.target.value as Preferences['font_family'] })}>
            {['Times New Roman', 'Arial', 'Calibri'].map(font => <option key={font}>{font}</option>)}
          </select>
        </label>
        <label className={field}>Размер шрифта, пт
          <select className="input-field" value={value.font_size_pt}
            onChange={e => change({ font_size_pt: Number(e.target.value) })}>
            {[10, 12, 14, 16, 18, 20, 24].map(size => <option key={size}>{size}</option>)}
          </select>
        </label>
        {([['line_spacing', 'Межстрочный интервал', 1, 3], ['first_line_indent_cm', 'Отступ первой строки, см', 0, 5]] as const)
          .map(([key, title, min, max]) => (
            <label key={key} className={field}>{title}
              <input type="number" className="input-field" required step="any" min={min} max={max}
                value={Number.isNaN(value[key]) ? '' : value[key]} onChange={e => change({ [key]: e.target.valueAsNumber })} />
            </label>
          ))}
      </div>
      <fieldset className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <legend className="mb-3 font-semibold">Поля страницы, мм</legend>
        {margins.map(([key, title]) => (
          <label key={key} className={field}>{title}
            <input type="number" required min={10} max={40} className="input-field"
              value={value.page_margins[key] || ''}
              onChange={e => change({ page_margins: { ...value.page_margins, [key]: e.target.valueAsNumber } })} />
          </label>
        ))}
      </fieldset>
      <div className="flex flex-wrap gap-5">
        {([['title_page', 'Титульный лист'], ['table_of_contents', 'Оглавление']] as const).map(([key, title]) => (
          <label key={key} className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="h-4 w-4 accent-brand" checked={value[key]}
              onChange={e => change({ [key]: e.target.checked })} />{title}
          </label>
        ))}
      </div>
    </div>
  );
}
