import { NavLink } from 'react-router-dom';
import { processing, projectLink, statuses } from '@/api/projects';
import { useProjects } from '@/lib/useProjects';

export function ProjectHistoryPanel() {
  const { page, error, reload } = useProjects('limit=10');
  return (
    <nav className="space-y-2 text-sm" aria-label="История проектов">
      <p className="px-2 font-semibold">Недавние проекты</p>
      {error ? <div role="alert" className="px-2">{error} <button className="text-brand" onClick={reload}>Повторить</button></div>
        : !page ? <p role="status">Загружаем…</p>
        : !page.total ? <p className="p-2 text-zinc-500">Здесь появятся ваши проекты.</p>
        : <ul className="max-h-[min(50vh,320px)] overflow-y-auto">
          {page.items.map(project => (
            <li key={project.project_id}>
              {processing(project) ? <p className="truncate p-2 text-zinc-500">{statuses[project.status]} · {project.title}</p> :
                <NavLink to={projectLink(project)} state={{ title: project.title }} title={project.title}
                  className="block truncate rounded-lg p-2 hover:bg-violet-50 aria-[current=page]:bg-brand-light">
                  <span className="block text-xs text-zinc-500">{statuses[project.status]}</span>
                  {project.title}
                </NavLink>}
            </li>
          ))}
        </ul>}
      <NavLink className="block border-t border-line px-2 pt-2 font-medium text-brand" to="/history">Все отчёты</NavLink>
    </nav>
  );
}
