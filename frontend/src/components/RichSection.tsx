import { useEffect } from 'react';
import { EditorContent, useEditor, useEditorState, type Editor, type JSONContent } from '@tiptap/react';
import { Node } from '@tiptap/core';
import StarterKit from '@tiptap/starter-kit';
import { TableKit } from '@tiptap/extension-table';
import TextAlign from '@tiptap/extension-text-align';
import { TextStyleKit } from '@tiptap/extension-text-style';
import type { DraftBlock, DraftSection } from '@/api/client';

const figure = Node.create({
  name: 'figureBlock', group: 'block', atom: true,
  addAttributes: () => ({ imageId: { default: '' }, caption: { default: '' } }),
  renderHTML: ({ node }) => ['figure', {}, '▧ ' + (node.attrs.caption || 'Изображение')],
});
const pageBreak = Node.create({
  name: 'pageBreak', group: 'block', atom: true,
  renderHTML: () => ['div', { class: 'page-break' }, 'Разрыв страницы'],
});

function paragraph(text = ''): JSONContent {
  return { type: 'paragraph', content: text ? [{ type: 'text', text }] : [] };
}

function fromBlock(block: DraftBlock): JSONContent {
  switch (block.type) {
    case 'table':
      return { type: 'table', content: block.rows?.map(row => ({
        type: 'tableRow', content: row.map(value => ({ type: 'tableCell', content: [paragraph(value)] })),
      })) };
    case 'image': return { type: 'figureBlock', attrs: { imageId: block.image_id, caption: block.caption } };
    case 'page_break': return { type: 'pageBreak' };
    case 'heading': return { ...paragraph(block.text ?? ''), type: 'heading', attrs: { level: 2 } };
    default: return paragraph(block.text ?? '');
  }
}

function plain(node: JSONContent): string {
  if (node.type === 'hardBreak') return '\n';
  return node.text ?? node.content?.map(plain).join(['paragraph', 'heading'].includes(node.type ?? '') ? '' : '\n') ?? '';
}

// Keep the existing document service payload alongside the editable rich text.
function toBlock(node: JSONContent, id: string): DraftBlock {
  switch (node.type) {
    case 'table':
      return { id, type: 'table', rows: node.content?.map(row => row.content?.map(plain) ?? []) };
    case 'figureBlock': return { id, type: 'image', image_id: node.attrs?.imageId, caption: node.attrs?.caption };
    case 'pageBreak': return { id, type: 'page_break' };
    default: return { id, type: node.type === 'heading' ? 'heading' : 'paragraph', text: plain(node) };
  }
}

export function toBlocks(section: DraftSection, json: JSONContent) {
  return (json.content ?? []).map((node, i) => toBlock(node, section.blocks[i]?.id ?? crypto.randomUUID()));
}

type Props = {
  section: DraftSection;
  saved?: JSONContent;
  locked: boolean;
  register: (id: string, editor: Editor | null) => void;
  update: (json: JSONContent) => void;
};

export function RichSection({ section, saved, locked, register, update }: Props) {
  const editor = useEditor({
    extensions: [
      StarterKit.configure({ link: false, horizontalRule: false, codeBlock: false }),
      TextStyleKit, figure, pageBreak,
      TextAlign.configure({ types: ['paragraph', 'heading'] }),
      TableKit.configure({ table: { resizable: true, cellMinWidth: 48, handleWidth: 7 } }),
    ],
    content: saved ?? { type: 'doc', content: section.blocks.length ? section.blocks.map(fromBlock) : [paragraph()] },
    editorProps: { attributes: { role: 'textbox', 'aria-label': 'Текст раздела', 'aria-multiline': 'true' } },
    onUpdate: ({ editor }) => {
      const json = editor.getJSON();
      update(json);
    },
  });
  useEffect(() => {
    if (!editor) return;
    register(section.id, editor);
    return () => register(section.id, null);
  }, [editor, register, section.id]);
  useEffect(() => { editor?.setEditable(!locked, false); }, [editor, locked]);
  return <EditorContent editor={editor} />;
}

const alignments = { left: 'Слева', center: 'По центру', right: 'Справа', justify: 'По ширине' };

export function Formatting({ editor, defaults }: { editor: Editor; defaults: { fontFamily: string; fontSize: string } }) {
  useEditorState({ editor, selector: ctx => ctx.transactionNumber });
  const run = () => editor.chain().focus();
  return <>
    <button title="Отменить" onClick={() => run().undo().run()}>↶</button>
    <button title="Повторить" onClick={() => run().redo().run()}>↷</button>
    <select aria-label="Шрифт" value={editor.getAttributes('textStyle').fontFamily || defaults.fontFamily}
      onChange={e => run().setFontFamily(e.target.value).run()}>
      {['Times New Roman', 'Arial', 'Calibri'].map(name => <option key={name}>{name}</option>)}
    </select>
    <select aria-label="Размер" value={editor.getAttributes('textStyle').fontSize || defaults.fontSize}
      onChange={e => run().setFontSize(e.target.value).run()}>
      {[10, 12, 14, 16, 18, 20, 24].map(size => <option key={size} value={size + 'pt'}>{size}</option>)}
    </select>
    <button title="Полужирный" aria-pressed={editor.isActive('bold')} onClick={() => run().toggleBold().run()}><b>Ж</b></button>
    <button title="Курсив" aria-pressed={editor.isActive('italic')} onClick={() => run().toggleItalic().run()}><i>К</i></button>
    <button title="Подчёркнутый" aria-pressed={editor.isActive('underline')} onClick={() => run().toggleUnderline().run()}><u>Ч</u></button>
    {Object.entries(alignments).map(([align, label]) => (
      <button key={align} title={label} aria-label={label} aria-pressed={editor.isActive({ textAlign: align })}
        onClick={() => run().setTextAlign(align).run()}>
        <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
          {[3, 7, 11, 15].map((y, i) => {
            const x = i % 2 && align !== 'justify' ? (align === 'right' ? 7 : align === 'center' ? 4 : 1) : 1;
            return <rect key={y} x={x} y={y} height="1.6" width={i % 2 && align !== 'justify' ? 10 : 16} fill="currentColor" />;
          })}
        </svg>
      </button>
    ))}
    <button title="Маркированный список" onClick={() => run().toggleBulletList().run()}>• Список</button>
    <button title="Нумерованный список" onClick={() => run().toggleOrderedList().run()}>1. Список</button>
    {editor.isActive('table') && <>
      <button onClick={() => run().addRowAfter().run()}>+ Строка</button>
      <button onClick={() => run().addColumnAfter().run()}>+ Столбец</button>
      <button onClick={() => run().mergeOrSplit().run()}>Объединить / разделить</button>
      <button onClick={() => run().deleteTable().run()}>Удалить таблицу</button>
    </>}
  </>;
}
