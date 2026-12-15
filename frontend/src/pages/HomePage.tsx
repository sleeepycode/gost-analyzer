import { Link } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import { clearWizardSession } from '@/lib/wizardSessionStorage';

function ReportIllustration() {
  return (
    <svg aria-hidden="true" viewBox="0 0 400 300" className="absolute right-0 top-1/2 hidden w-[43%] -translate-y-1/2 md:block">
      <defs>
        <pattern id="grid" width="17" height="17" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r="1.2" fill="#bba9fa" />
        </pattern>
        <linearGradient id="cover" x2="1" y2="1">
          <stop stopColor="#9676ff" /><stop offset="1" stopColor="#5732ca" />
        </linearGradient>
      </defs>
      <rect x="14" y="46" width="357" height="213" fill="url(#grid)" />
      <g transform="rotate(13 228 162)">
        <rect x="144" y="52" width="170" height="222" rx="14" fill="url(#cover)" />
        <path d="M296 54v218" stroke="#4326a4" strokeWidth="5" opacity=".5" />
      </g>
      <g transform="rotate(-10 178 148)">
        <rect x="98" y="44" width="174" height="224" rx="12" fill="#372780" opacity=".13" />
        <rect x="94" y="36" width="174" height="224" rx="12" fill="white" />
        <path d="M117 65h40M117 90h112M117 103h79" stroke="#34265c" strokeWidth="7" strokeLinecap="round" />
        <path d="M117 126h124M117 138h100M117 222h122M117 234h90" stroke="#dedbf4" strokeWidth="5" strokeLinecap="round" />
        <path d="M117 203l32-32 31 12 38-31 25 11v40Z" fill="#efeaff" />
        <path d="M117 203l32-32 31 12 38-31 25 11" fill="none" stroke="#805cea" strokeWidth="4" strokeLinejoin="round" />
      </g>
      <g transform="rotate(36 283 178)">
        <rect x="273" y="94" width="21" height="142" rx="7" fill="#ffad51" />
        <path d="M273 232h21l-10.5 26Z" fill="#ffe2c0" />
        <path d="M279 247h9l-4.5 11Z" fill="#322453" />
        <path d="M273 113h21" stroke="#372660" strokeWidth="7" />
        <path d="M279 117v115" stroke="#ffda91" strokeWidth="5" />
      </g>
      <path d="M60 75q0 17 17 17-17 0-17 17 0-17-17-17 17 0 17-17M327 36q0 12 12 12-12 0-12 12 0-12-12-12 12 0 12-12" fill="#6842df" />
    </svg>
  );
}

const actions = [
  { mode: 'blank', title: 'Создать отчёт', text: 'Начните с чистого листа. Добавьте разделы, таблицы и рисунки в редакторе.',
    icon: 'M14 3H5v18h14V8l-5-5Zm0 0v5h5m-7 3v7m-3.5-3.5h7' },
  { mode: 'upload', title: 'Загрузить DOCX', text: 'Откройте готовую работу, проверьте оформление и скачайте итоговый документ.',
    icon: 'M12 16V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4' },
];

export function HomePage() {
  const { user, authLoading } = useAuth();

  return (
    <div className="mx-auto max-w-5xl space-y-8 md:pt-4">
      <header className="relative overflow-hidden rounded-3xl border border-violet-100 bg-gradient-to-br from-[#f3efff] to-[#e1dbff] px-6 py-9 md:px-12 md:py-14">
        <div className="relative z-10 md:w-[57%]">
          <h1 className="text-3xl font-bold leading-tight tracking-tight md:text-[40px] md:leading-[1.15]">
            {user ? 'Рабочее пространство' : <>Оформление отчётов<br />по ГОСТу</>}
          </h1>
          <p className="mt-4 max-w-md leading-relaxed text-zinc-700">
            {user ? 'Создайте новый отчёт или продолжите работу над документом из истории проектов.'
              : 'Пишите в редакторе или загрузите готовую работу. Результат можно скачать в формате Word.'}
          </p>
          {!user && !authLoading && (
            <Link className="btn-primary mt-6" to="/login?mode=register">Создать аккаунт</Link>
          )}
        </div>
        <ReportIllustration />
      </header>
      <section aria-labelledby="actions">
        <h2 id="actions" className="mb-4 text-xl font-semibold tracking-tight">Новый проект</h2>
        <div className="grid gap-4 md:grid-cols-2 md:gap-6">
          {actions.map(({ mode, title, text, icon }) => (
            <Link key={mode}
              to={user ? (mode === 'blank' ? '/project/new/blank' : '/project/new') : '/login?start=' + mode}
              onClick={() => { if (user && mode === 'upload') clearWizardSession(user.userId); }}
              className="card-panel group p-6 transition-colors hover:border-brand/50">
              <div className="flex items-center justify-between">
                <span className={`grid h-12 w-12 place-items-center rounded-xl ${mode === 'blank' ? 'bg-brand-light text-brand' : 'bg-teal-50 text-teal-700'}`}>
                  <svg width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true">
                    <path d={icon} />
                  </svg>
                </span>
                <span className="text-2xl text-zinc-400 group-hover:text-brand" aria-hidden="true">→</span>
              </div>
              <h3 className="mt-5 text-lg font-semibold">{title}</h3>
              <p className="mt-1 text-sm leading-6 text-zinc-600">{text}</p>
            </Link>
          ))}
        </div>
        {!user && !authLoading && <p className="mt-4 text-sm text-zinc-600">Для работы с проектами потребуется вход в аккаунт.</p>}
      </section>
    </div>
  );
}
