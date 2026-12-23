import type { JSONContent } from '@tiptap/react';
import type { DocumentDraft } from '@/api/client';
import type { Approval } from '@/components/ContentReview';

export function applyReview(draft: DocumentDraft, approval: Approval): DocumentDraft {
  const stale = 'Работа изменилась. Повторите проверку.';
  if (String(draft.version) !== approval.revision) throw new Error(stale);
  const next = structuredClone(draft);
  const rich = (next.settings.richSections ?? {}) as Record<string, JSONContent>;
  const additions = [];
  for (const change of approval.changes) {
    const [kind, i, j] = change.target.split(':');
    const text = change.text.trim();
    if (!text) throw new Error('Заполните текст правки.');
    if (kind === 'd') {
      const section = next.sections[Number(i)];
      const block = section?.blocks[Number(j)];
      if (block?.type !== 'paragraph' || block.text !== change.original) throw new Error(stale);
      if (rich[section.id]) {
        const node = rich[section.id].content?.[Number(j)];
        const part = node?.content?.[0];
        if (node?.type !== 'paragraph' || node.content?.length !== 1 || part?.type !== 'text' || part.text !== block.text) throw new Error(stale);
        part.text = text;
      }
      block.text = text;
    } else if (kind === 's') {
      const blocks = text.split(/\r?\n/).filter(line => line.trim()).map(line =>
        ({ id: crypto.randomUUID(), type: 'paragraph' as const, text: line.trim() }));
      if (change.emptyIndex != null) {
        const section = next.sections[change.emptyIndex];
        if (!section || section.blocks.some(b => b.type !== 'paragraph' || b.text?.trim()) ||
            rich[section.id]?.content?.some(n => n.type !== 'paragraph' || n.content?.length)) throw new Error(stale);
        section.blocks = blocks;
        delete rich[section.id];
      } else {
        additions.push({ order: Number(i), title: change.title, blocks });
      }
    } else throw new Error(stale);
  }
  const headings = [/^введение/i, /^теор/i, /^(практич|ход работы|эксперимент)/i, /^(заключение|вывод)/i, /^(список|литература|приложение)/i];
  for (const { order, title, blocks } of additions) {
    const index = next.sections.findIndex(s => headings.findIndex(re => re.test(s.title.trim())) > order);
    next.sections.splice(order === 0 ? 0 : index < 0 ? next.sections.length : index, 0,
      { id: crypto.randomUUID(), title, blocks });
  }
  return next;
}
