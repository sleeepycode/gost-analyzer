import { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import { listProjectHistory, type ProjectHistoryEntry } from '@/lib/projectHistoryStorage';

const itemCls = ({ isActive }: { isActive: boolean }) =>
  `block truncate rounded-lg px-2 py-2 text-left text-sm transition ${
    isActive ? 'bg-violet-100 font-medium text-brand-dark' : 'text-zinc-600 hover:bg-violet-50 hover:text-zinc-900'
  }`;

export function ProjectHistoryPanel() {
  const { user } = useAuth();
  const [items, setItems] = useState<ProjectHistoryEntry[]>([]);

  useEffect(() => {
    if (!user) {
      setItems([]);
      return;
    }
    const refresh = () => setItems(listProjectHistory(user.userId));
    refresh();
    window.addEventListener('oform:project-history', refresh);
    return () => window.removeEventListener('oform:project-history', refresh);
  }, [user]);

  if (!user) return null;

  return (
    <nav
      className="w-full space-y-2"
      aria-label="История проектов"
    >
      <p className="px-2 text-sm font-semibold text-zinc-900">История проектов</p>
      {items.length === 0 ? (
        <p className="px-2 py-2 text-xs leading-relaxed text-zinc-500">Здесь появятся ваши проекты.</p>
      ) : (
        <ul className="max-h-[min(50vh,320px)] space-y-0.5 overflow-y-auto">
          {items.map((e) => (
            <li key={e.projectId}>
              <NavLink to={`/project/${e.projectId}${e.status === 'draft' ? '/edit' : ''}`} className={itemCls} title={e.title || e.filename}>
                {e.status === 'draft' && <span className="block text-[10px] text-brand-dark">Черновик</span>}
                {e.title.trim() || e.filename}
              </NavLink>
            </li>
          ))}
        </ul>
      )}
    </nav>
  );
}

export function notifyProjectHistoryChanged() {
  window.dispatchEvent(new Event('oform:project-history'));
}
