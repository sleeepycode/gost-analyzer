import { useRef, useState } from 'react';
import { Node } from '@tiptap/core';
import type { Editor } from '@tiptap/react';
import katex from 'katex';
import 'katex/dist/katex.min.css';

const options = { trust: false, maxExpand: 100, maxSize: 10, throwOnError: true };
const examples = [String.raw`\frac{a}{b}`, String.raw`\sqrt{x^2+y^2}`, String.raw`\sum_{i=1}^{n} x_i`];

export const equation = Node.create({
  name: 'equation', group: 'inline', inline: true, atom: true,
  addAttributes: () => ({ latex: { default: '' } }),
  renderHTML: ({ node }) => ['span', {}, String(node.attrs.latex)],
  addNodeView: () => ({ node }) => {
    const span = document.createElement('span');
    span.className = 'report-equation';
    const latex = String(node.attrs.latex).slice(0, 1000);
    span.title = latex;
    try { katex.render(latex, span, options); }
    catch { span.textContent = latex || 'Формула'; }
    return { dom: span, ignoreMutation: () => true };
  },
});

export function EquationButton({ editor }: { editor: Editor }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [latex, setLatex] = useState('');
  const editing = editor.isActive('equation');
  let preview = '';
  if (latex.trim()) {
    try { preview = katex.renderToString(latex, options); }
    catch { /* Incomplete expressions stay editable. */ }
  }
  function apply() {
    if (!preview) return;
    dialog.current?.close();
    const chain = editor.chain().focus();
    if (editing) chain.updateAttributes('equation', { latex }).run();
    else chain.insertContent({ type: 'equation', attrs: { latex } }).run();
  }
  return <>
    <button onClick={() => {
      setLatex(editor.getAttributes('equation').latex ?? '');
      dialog.current?.showModal();
    }}>{editing ? 'Изменить формулу' : '∑ Формула'}</button>
    <dialog ref={dialog} aria-label="Формула" className="m-auto w-[30rem] rounded-2xl p-5 shadow-xl backdrop:bg-black/30">
      <label className="font-semibold">Формула в LaTeX
        <input autoFocus className="my-3 block w-full rounded-lg border p-2 font-mono" maxLength={1000}
          value={latex} placeholder="E=mc^2" onChange={event => setLatex(event.target.value)}
          onKeyDown={event => { if (event.key === 'Enter') apply(); }} />
      </label>
      {examples.map(example => <button key={example} onClick={() => setLatex(example)}>{example}</button>)}
      {preview ? <div className="my-4 overflow-auto bg-violet-50 p-5 text-center text-lg"
        dangerouslySetInnerHTML={{ __html: preview }} /> :
        <p className="my-4">{latex ? 'Проверьте синтаксис формулы' : 'Введите выражение или выберите пример'}</p>}
      <div className="flex justify-end gap-2">
        <button onClick={() => dialog.current?.close()}>Отмена</button>
        <button className="bg-violet-100" disabled={!preview} onClick={apply}>{editing ? 'Применить' : 'Вставить'}</button>
      </div>
    </dialog>
  </>;
}
