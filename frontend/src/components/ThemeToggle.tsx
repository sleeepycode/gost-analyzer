import { useEffect, useState } from 'react';

const storageKey = 'oformlyator.theme';

export function ThemeToggle() {
  const [dark, setDark] = useState(document.documentElement.dataset.theme === 'dark');

  function apply(value: boolean) {
    document.documentElement.dataset.theme = value ? 'dark' : 'light';
    setDark(value);
  }

  useEffect(() => {
    const preference = matchMedia('(prefers-color-scheme: dark)');
    function sync() {
      let saved;
      try { saved = localStorage.getItem(storageKey); } catch { /* Storage is optional. */ }
      apply(saved === 'dark' || (saved !== 'light' && preference.matches));
    }
    preference.addEventListener('change', sync);
    window.addEventListener('storage', sync);
    return () => {
      preference.removeEventListener('change', sync);
      window.removeEventListener('storage', sync);
    };
  }, []);

  function toggle() {
    apply(!dark);
    try { localStorage.setItem(storageKey, dark ? 'light' : 'dark'); } catch { /* Session only. */ }
  }

  const label = dark ? 'Включить светлую тему' : 'Включить тёмную тему';
  return (
    <button className="theme-toggle" type="button" aria-label={label} title={label} onClick={toggle}>
      <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor"
        strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <g className="sun">
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" />
        </g>
        <path className="moon" d="M20.7 14A9 9 0 0 1 10 3.3 9 9 0 1 0 20.7 14Z" />
      </svg>
    </button>
  );
}
