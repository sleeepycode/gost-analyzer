import { createContext, useContext, useState } from 'react';
import { Node } from '@tiptap/core';
import { NodeViewWrapper, ReactNodeViewRenderer, type NodeViewProps, type JSONContent } from '@tiptap/react';
import type { DocumentDraft } from '@/api/client';

type Target = { id: string; label: string; title: string };
export const ReferenceContext = createContext<Target[]>([]);

function LinkView({ node }: NodeViewProps) {
  const target = useContext(ReferenceContext).find(item => item.id === node.attrs.target);
  return <NodeViewWrapper as="span" contentEditable={false} title={target?.title}
    className={target ? 'text-violet-800' : 'bg-red-100 text-red-800'}>
    {target?.label ?? '[Объект удалён]'}
  </NodeViewWrapper>;
}

export const reference = Node.create({
  name: 'crossReference', inline: true, group: 'inline', atom: true,
  addAttributes: () => ({ target: { default: '' } }),
  renderHTML: () => ['span', {}, '[Ссылка]'],
  addNodeView: () => ReactNodeViewRenderer(LinkView),
});

export function sources(draft: DocumentDraft) {
  const ids = draft.settings.sourceIds;
  return (draft.bibliography ?? []).map((title, i) => ({
    id: Array.isArray(ids) && typeof ids[i] === 'string' ? ids[i] : 'legacy-' + i, title,
  }));
}

export function targets(draft: DocumentDraft, rich: Record<string, JSONContent>) {
  const items: Target[] = [];
  let tables = 0, figures = 0;
  for (const section of draft.sections) {
    const nodes = rich[section.id]?.content ?? [];
    section.blocks.forEach((block, i) => {
      const attrs = nodes[i]?.attrs;
      if (block.type === 'image') items.push({ id: 'figure:' + block.image_id,
        label: 'Рисунок ' + ++figures, title: block.caption || 'Изображение' });
      if (block.type === 'table') items.push({ id: 'table:' + (attrs?.referenceId || section.id + ':' + i),
        label: 'Таблица ' + ++tables, title: block.caption || 'Без названия' });
    });
  }
  return items.concat(sources(draft).map(({ id, title }, i) => ({ id: 'source:' + id, title, label: '[' + (i + 1) + ']' })));
}

export function SourcePanel({ draft, change }: { draft: DocumentDraft; change: (next: DocumentDraft) => void }) {
  const [value, setValue] = useState('');
  const list = sources(draft);
  function save(next: typeof list) {
    change({ ...draft, bibliography: next.map(item => item.title),
      settings: { ...draft.settings, sourceIds: next.map(item => item.id) } });
  }
  function move(i: number, step: number) {
    const next = [...list];
    next.splice(i + step, 0, ...next.splice(i, 1));
    save(next);
  }
  return <>
    <h2>Источники</h2>
    {list.map((item, i) => <div key={item.id} className="mb-3 border-b">
      <label>Источник {i + 1}
        <textarea className="w-full rounded border p-2" value={item.title}
          onChange={e => save(list.map(row => row === item ? { ...item, title: e.target.value } : row))} />
      </label>
      <div className="flex">
        <button title="Выше" disabled={!i} onClick={() => move(i, -1)}>↑</button>
        <button title="Ниже" disabled={i === list.length - 1} onClick={() => move(i, 1)}>↓</button>
        <button onClick={() => {
          if (window.confirm('Удалить источник? Ссылки на него потребуется заменить.')) save(list.filter(row => row !== item));
        }}>Удалить</button>
      </div>
    </div>)}
    <textarea className="w-full rounded border p-2" aria-label="Новый источник" placeholder="Автор, название, год"
      value={value} onChange={event => setValue(event.target.value)} />
    <button disabled={!value.trim()} onClick={() => {
      save([...list, { id: crypto.randomUUID(), title: value.trim() }]);
      setValue('');
    }}>+ Добавить источник</button>
  </>;
}
