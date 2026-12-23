import { AiProvider, AiStatus } from '@/components/AiStatus';
import { useLayoutEffect, useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { avatarSrc, getProfile } from '@/api/profile';
import { ThemeToggle } from '@/components/ThemeToggle';
import { BrandLogo } from '@/components/BrandLogo';
import { ProjectHistoryPanel } from '@/components/ProjectHistoryNav';
import { useAuth } from '@/context/AuthContext';

export function AppShell() {
  const { user, logout } = useAuth();
  const { key, pathname, search } = useLocation();
  const start = pathname === '/login' ? new URLSearchParams(search).get('start') : null;
  const intent = start === 'blank' || start === 'upload' || start === 'history' ? 'start=' + start : '';
  const [panel, setPanel] = useState<'history' | 'account' | null>(null);
  const [avatar, setAvatar] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    setAvatar(null);
    if (user) getProfile().then(profile => {
      if (active) setAvatar(profile.avatar_url);
    }).catch(() => { /* Keep the initial when the profile is unavailable. */ });
    return () => { active = false; };
  }, [user]);

  const main = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const transition = main.current?.animate?.(
      [{ opacity: 0.35, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }],
      { duration: 260, easing: 'cubic-bezier(.2,.8,.2,1)' },
    );
    return () => transition?.cancel();
  }, [pathname]);

  const controls = useRef<HTMLDivElement>(null);

  useEffect(() => setPanel(null), [key, user?.userId]);

  useEffect(() => {
    if (!panel) return;
    function closeOutside(event: Event) {
      if (!controls.current?.contains(event.target as Node)) setPanel(null);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        controls.current?.querySelector<HTMLButtonElement>('[aria-expanded="true"]')?.focus();
        setPanel(null);
      }
    }
    document.addEventListener('pointerdown', closeOutside);
    document.addEventListener('focusin', closeOutside);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', closeOutside);
      document.removeEventListener('focusin', closeOutside);
      document.removeEventListener('keydown', onKey);
    };
  }, [panel]);

  return (
    <AiProvider enabled={!!user}>
    <div className="min-h-screen">
      <header className="relative z-30 border-b border-line bg-surface/90 backdrop-blur-md">
        <nav aria-label="Основная навигация" className="mx-auto flex h-[68px] max-w-[76rem] items-center gap-2 px-4 sm:gap-4 md:gap-6 md:px-8">
          <Link to="/" className="mr-auto flex items-center gap-2 text-lg font-bold tracking-tight" aria-label="Оформлятор — главная">
            <BrandLogo />
            <span className="hidden min-[480px]:inline">Оформлятор</span>
          </Link>
          {user && <div className="hidden lg:flex"><AiStatus /></div>}
          <ThemeToggle />
          {user ? (
            <>
              <NavLink to="/" className="nav-action hidden sm:inline-flex">Главная</NavLink>
              <NavLink to="/project/new/blank" className="nav-action">Новый отчёт</NavLink>
              <div ref={controls} className="relative flex items-center gap-2 sm:gap-6">
                <button type="button" className="nav-action" aria-label="История проектов"
                  aria-expanded={panel === 'history'} onClick={() => setPanel(panel === 'history' ? null : 'history')}>
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M3 5v5h5M3 10a9 9 0 1 1 1 7M12 7v5l3 2" />
                  </svg>
                  <span className="hidden sm:inline">История</span>
                </button>
                <button type="button" className="flex items-center gap-2 rounded-full" aria-label="Меню аккаунта"
                  aria-expanded={panel === 'account'} onClick={() => setPanel(panel === 'account' ? null : 'account')}>
                  <span className="relative grid h-9 w-9 place-items-center overflow-hidden rounded-full bg-brand-light text-sm font-bold text-brand-dark">
                    {user.email[0]?.toUpperCase()}
                    {avatar && <img key={avatar} src={avatarSrc(avatar)} alt="" referrerPolicy="no-referrer"
                      className="absolute inset-0 h-full w-full object-cover" onError={() => setAvatar(null)} />}
                  </span>
                  <span className="hidden max-w-40 truncate text-sm font-medium lg:inline">{user.email}</span>
                </button>
                {panel && (
                  <div key={panel} className="menu-pop card-panel absolute right-0 top-full mt-3 w-[min(20rem,90vw)] p-3">
                    {panel === 'history' ? <ProjectHistoryPanel /> : (
                      <>
                        <p className="truncate border-b border-line px-2 pb-3 text-sm">{user.email}</p>
                        <Link className="mt-2 block rounded-lg p-2 text-sm font-medium hover:bg-brand-light" to="/profile">
                          Личный кабинет
                        </Link>
                        <button className="mt-2 w-full rounded-lg p-2 text-left text-sm text-red-700 hover:bg-red-50"
                          onClick={() => { setPanel(null); logout(); }}>Выйти</button>
                      </>
                    )}
                  </div>
                )}
              </div>
            </>
          ) : (
            <>
              <Link to={{ pathname: '/login', search: intent }} className="nav-action">Войти</Link>
              <Link to={{ pathname: '/login', search: intent ? intent + '&mode=register' : 'mode=register' }} className="btn-primary px-3 sm:px-5">Регистрация</Link>
            </>
          )}
        </nav>
        {user && <div className="flex justify-center pb-2 lg:hidden"><AiStatus /></div>}
      </header>
      <main ref={main} className="p-4 md:p-8">
        <Outlet context={setAvatar} />
      </main>
    </div>
    </AiProvider>
  );
}
