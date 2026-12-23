import { Link, Navigate } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import { Dashboard } from '@/components/Dashboard';

function ReportIllustration() {
  return (
    <svg className="report-art" aria-hidden="true" viewBox="0 0 420 340" fill="none">
      <defs>
        <linearGradient id="binder" x2=".8" y2="1">
          <stop stopColor="#b6a4ff" /><stop offset=".45" stopColor="#8964f8" /><stop offset="1" stopColor="#512abc" />
        </linearGradient>
        <linearGradient id="paper" x2=".3" y2="1">
          <stop stopColor="#fff" /><stop offset="1" stopColor="#f4f2ff" />
        </linearGradient>
        <linearGradient id="graph" x2="0" y2="1">
          <stop stopColor="#9b80ff" stopOpacity=".55" /><stop offset="1" stopColor="#c3b4ff" stopOpacity=".1" />
        </linearGradient>
        <pattern id="dots" width="17" height="17" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r="1.25" fill="currentColor" opacity=".34" />
        </pattern>
      </defs>
      <rect x="14" y="46" width="390" height="250" fill="url(#dots)" />
      <circle cx="212" cy="170" r="154" stroke="currentColor" opacity=".2" />
      <ellipse cx="212" cy="170" rx="204" ry="97" stroke="currentColor" opacity=".38" strokeDasharray="5 6" transform="rotate(-27 212 170)" />
      <g className="report-stack">
        <g transform="rotate(12 240 173)">
          <rect x="142" y="56" width="182" height="238" rx="16" fill="#4e2ead" />
          <rect x="142" y="50" width="182" height="238" rx="16" fill="url(#binder)" stroke="#baa7ff" />
          <path d="M302 51v236" stroke="#4326a4" strokeWidth="6" opacity=".6" />
        </g>
        <g transform="rotate(-9 194 165)">
          <rect x="106" y="48" width="181" height="236" rx="14" fill="#beb2f3" />
          <rect x="103" y="43" width="181" height="236" rx="14" fill="#e1dcff" />
          <rect x="99" y="38" width="181" height="236" rx="14" fill="url(#paper)" stroke="#fff" strokeWidth="2" />
          <g strokeLinecap="round">
            <path d="M123 67h26" stroke="#7753e8" strokeWidth="9" />
            <path d="M123 95h112m-112 14h79" stroke="#373054" strokeWidth="7" />
            <path d="M123 131h130m-130 11h98m-98 92h127m-127 11h72" stroke="#d7d4ec" strokeWidth="5" />
            <path d="M123 172h130m-130 21h130m-130 21h130" stroke="#e0ddf4" />
            <path d="M123 205l29-21 29 9 43-34 29 12v43H123Z" fill="url(#graph)" />
            <path className="chart-stroke" pathLength="1" d="M123 205l29-21 29 9 43-34 29 12" stroke="#7952eb" strokeWidth="4" strokeLinejoin="round" />
            <circle cx="224" cy="159" r="5" fill="#7952eb" stroke="white" strokeWidth="2" />
          </g>
        </g>
      </g>
      <g transform="translate(97 236)">
        <g className="art-check">
          <circle r="30" fill="#169e88" stroke="#f0fffc" strokeWidth="4" />
          <path d="M-12 0l8 8L13-9" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
        </g>
      </g>
      <g transform="rotate(35 310 178)">
        <rect x="299" y="95" width="22" height="151" rx="7" fill="#f79944" />
        <path d="M299 245h22l-11 27Z" fill="#ffdfae" />
        <path d="M305 261h10l-5 11Z" fill="#322453" />
        <path d="M305 103v140" stroke="#ffda91" strokeWidth="6" strokeLinecap="round" />
        <path d="M299 118h22" stroke="#47316b" strokeWidth="8" />
      </g>
      <path d="M60 66q0 19 19 19-19 0-19 19 0-19-19-19 19 0 19-19M349 41q0 14 14 14-14 0-14 14 0-14-14-14 14 0 14-14" fill="currentColor" />
    </svg>
  );
}

export function HistoryPage() {
  const { user, authLoading } = useAuth();
  if (authLoading) return <p role="status">Проверяем вход…</p>;
  return user ? <Dashboard key={user.userId} userId={user.userId} /> : <Navigate replace to="/login?start=history" />;
}

const features = [
  ['Редактор', 'Добавляйте разделы, таблицы, формулы и рисунки. Черновик сохраняется автоматически.', 'M14 4H5v16h14v-9M10 14l1-4 8-8 3 3-8 8-4 1Z'],
  ['Оформление по ГОСТу', 'Соберите оглавление по разделам и заполните титульный лист данными из профиля.', 'M4 5h16M4 10h10M4 15h6m3 2 3 3 6-7'],
  ['Экспорт в Word и PDF', 'Проверьте страницы в предпросмотре и скачайте отчёт для печати или дальнейших правок.', 'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4'],
];

export function HomePage() {
  const { user, authLoading } = useAuth();
  if (authLoading) return <p role="status">Проверяем вход…</p>;

  return (
    <div className="mx-auto max-w-6xl home-page md:pt-3">
      <header className="home-hero">
        <div className="hero-copy">
          <h1 className="hero-title">
            Учебные отчёты<br /><span className="text-brand-dark">по ГОСТу</span>
          </h1>
          <p className="hero-description">
            Оформлятор помогает подготовить лабораторную, практическую или курсовую работу. Начните с чистого листа или загрузите готовый документ Word.
          </p>
          <div className="hero-actions">
            <Link className="btn-primary min-h-12" to={user ? '/project/new/blank' : '/login?start=blank'}>
              Начать генерировать отчёт
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M4 12h16m-6-6 6 6-6 6" />
              </svg>
            </Link>
            <Link className="btn-secondary min-h-12" to="/history">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M3 5v5h5M3 10a9 9 0 1 1 1 7M12 7v5l3 2" />
              </svg>
              История отчётов
            </Link>
          </div>
        </div>
        <ReportIllustration />
      </header>
      <section className="features" aria-labelledby="features">
        <h2 id="features" className="mb-5 text-2xl font-semibold tracking-tight">Что умеет Оформлятор</h2>
        <div className="feature-grid">
          {features.map(([title, text, icon]) => (
            <article key={title} className="feature-card card-panel">
              <span className="feature-symbol">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true">
                  <path d={icon} />
                </svg>
              </span>
              <h3 className="mt-4 text-lg font-semibold tracking-tight">{title}</h3>
              <p className="mt-2 text-sm leading-6 text-zinc-600">{text}</p>
            </article>
          ))}
        </div>
        <p className="upload-note text-sm text-zinc-600">Уже есть работа в Word? <Link className="font-semibold text-brand hover:underline" to={user ? '/project/new' : '/login?start=upload'}>Загрузить DOCX</Link></p>
      </section>
    </div>
  );
}
