import { useId, type ReactNode } from 'react';

const paths = {
  profile: 'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2',
  education: 'M2 9l10-5 10 5-10 5L2 9Zm4 2v6q6 5 12 0v-6m4-2v8',
  staff: 'M14 8a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0ZM3 20v-1a5 5 0 0 1 5-5h5a5 5 0 0 1 5 5v1m-1-15a3.5 3.5 0 0 1 0 6.5m2 3q3 1 3 5',
  subjects: 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
  settings: 'M4 5h16M4 12h16M4 19h16M8 3v4m8 3v4m-6 3v4',
  new: 'M13 3H5v18h14v-8M10 15l1-4 8-8 3 3-8 8-4 1Z',
  upload: 'M12 16V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  history: 'M3 5v5h5M3 10a9 9 0 1 1 1 7M12 7v5l3 2',
  preview: 'M2 12Q12-3 22 12 12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
  arrow: 'M4 12h16m-6-6 6 6-6 6',
};

export function SectionIcon({ name, size = 18 }: { name: keyof typeof paths; size?: number }) {
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d={paths[name]} />
    </svg>
  );
}

type Section = 'new' | 'profile' | 'history' | 'upload' | 'preview';

function Illustration({ section }: { section: Section }) {
  const pattern = useId();
  return (
    <svg aria-hidden="true" className="section-art" viewBox="0 0 220 140" fill="none">
      <pattern id={pattern} width="12" height="12" patternUnits="userSpaceOnUse">
        <circle cx="2" cy="2" r="1" fill="currentColor" opacity=".38" />
      </pattern>
      <rect x="4" y="15" width="211" height="116" fill={'url(#' + pattern + ')'} />
      <ellipse cx="112" cy="71" rx="100" ry="43" transform="rotate(-20 112 71)" stroke="currentColor" strokeDasharray="4 5" opacity=".5" />
      <path d="M37 24q0 11 11 11-11 0-11 11 0-11-11-11 11 0 11-11m144-9q0 7 7 7-7 0-7 7 0-7-7-7 7 0 7-7" fill="currentColor" />
      <g transform="rotate(13 127 72)">
        <rect x="90" y="23" width="78" height="100" rx="8" fill="#7651e4" stroke="#ad95ff" />
        <path d="M158 24v98" stroke="#5031ad" strokeWidth="3" />
      </g>
      <g transform="rotate(-10 101 68)">
        <rect x="67" y="21" width="76" height="100" rx="8" fill="#c6b7ff" />
        <rect x="64" y="17" width="76" height="100" rx="8" fill="#faf9ff" />
        {section === 'profile' ? <>
          <circle cx="102" cy="50" r="22" fill="#ebe5ff" />
          <circle cx="102" cy="44" r="8" fill="#805bea" />
          <path d="M87 64a15 12 0 0 1 30 0q-15 13-30 0" fill="#805bea" />
          <path d="M84 83h36m-30 11h24" stroke="#b2a1e7" strokeWidth="4" strokeLinecap="round" />
        </> : <g strokeLinecap="round">
          <path d="M78 34h17" stroke="#7651e4" strokeWidth="5" />
          <path d="M78 50h47m-47 8h32" stroke="#393056" strokeWidth="4" />
          <path d="M78 73h47m-47 8h41m-41 8h47m-47 8h25" stroke="#d7d1ef" strokeWidth="3" />
        </g>}
      </g>
      {section === 'new' ? (
        <g transform="rotate(37 150 76)">
          <rect x="144" y="29" width="12" height="85" rx="4" fill="#ff9a43" />
          <path d="M147 33v79" stroke="#ffce88" strokeWidth="3" />
          <path d="M144 114h12l-6 15Z" fill="#ffdfa9" />
          <path d="M148 124h4l-2 5Z" fill="#39235c" />
          <path d="M144 41h12" stroke="#493172" strokeWidth="4" />
        </g>
      ) : (
        <g transform="translate(149 93)">
          <circle r="23" fill={section === 'history' ? '#6740d9' : '#118977'} stroke="white" strokeWidth="3" />
          <path d={paths[section === 'profile' ? 'settings' : section]} transform="translate(-12 -12)"
            stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </g>
      )}
    </svg>
  );
}

export function SectionHeader({ section, title, children }: {
  section: Section; title: string; children: ReactNode;
}) {
  return (
    <header className="section-banner">
      <div className="min-w-0">
        <h1>{title}</h1>
        <p>{children}</p>
      </div>
      <Illustration section={section} />
    </header>
  );
}
