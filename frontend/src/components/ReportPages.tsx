import { useLayoutEffect, useRef, useState, type CSSProperties } from 'react';

const defaults = { top: 20, right: 15, bottom: 20, left: 30 };
type Margins = typeof defaults;
const labels = { top: 'Сверху', right: 'Справа', bottom: 'Снизу', left: 'Слева' };
const sides = Object.keys(defaults) as Array<keyof Margins>;

export function readMargins(value: unknown): Margins {
  const result = { ...defaults };
  if (value && typeof value === 'object') {
    for (const side of sides) {
      const n = (value as Partial<Margins>)[side];
      if (typeof n === 'number' && Number.isFinite(n)) result[side] = Math.min(40, Math.max(10, Math.round(n)));
    }
  }
  return result;
}

export function MarginControls({ value, change, disabled }: {
  value: Margins; change: (next: Margins) => void; disabled: boolean;
}) {
  return <fieldset disabled={disabled} className="mt-5 border-t pt-3">
    <legend className="font-medium">Поля А4, мм</legend>
    {sides.map(side => <label key={side} className="mb-2 flex items-center justify-between">
      {labels[side]}
      <input type="number" min={10} max={40} step={1} key={value[side]}
        className="w-16 rounded border px-2 py-1" defaultValue={value[side]}
        onKeyDown={e => { if (e.key === 'Enter') e.currentTarget.blur(); }}
        onBlur={e => {
          const n = e.currentTarget.valueAsNumber;
          const next = readMargins({ ...value, [side]: Number.isFinite(n) ? n : value[side] });
          e.currentTarget.value = String(next[side]);
          if (next[side] !== value[side]) change(next);
        }} />
    </label>)}
    <button onClick={() => change(defaults)}>Сбросить поля</button>
  </fieldset>;
}

export function usePages(cover: boolean, margins: Margins, manualZoom: number | null) {
  const canvas = useRef<HTMLDivElement>(null);
  const flow = useRef<HTMLDivElement>(null);
  const [fitZoom, setFitZoom] = useState(100);
  const zoom = manualZoom ?? fitZoom;
  const paginated = CSS.supports('(column-wrap: wrap) and (column-height: 100px)');

  useLayoutEffect(() => {
    if (manualZoom !== null) return;
    const viewport = canvas.current!;
    const observer = new ResizeObserver(([entry]) => {
      // CSS uses 96 logical pixels per inch, regardless of screen density.
      const sheetWidth = 210 * 96 / 25.4;
      const percent = Math.floor(entry.contentRect.width * 100 / sheetWidth);
      setFitZoom(Math.max(20, Math.min(150, percent)));
    });
    observer.observe(viewport);
    return () => observer.disconnect();
  }, [manualZoom]);

  const [count, setCount] = useState(1);
  const [current, setCurrent] = useState(1);
  const total = count + Number(cover);
  const style = {
    zoom: zoom / 100,
    '--top': margins.top + 'mm', '--right': margins.right + 'mm',
    '--bottom': margins.bottom + 'mm', '--left': margins.left + 'mm',
    '--pages': total,
  } as CSSProperties;

  useLayoutEffect(() => {
    const viewport = canvas.current!;
    const content = flow.current!;
    if (!paginated) return;
    let frame = 0;
    function measure() {
      const first = content.getBoundingClientRect();
      const last = content.lastElementChild!.getBoundingClientRect();
      const stride = viewport.querySelector('.sheet-step')!.getBoundingClientRect().height;
      if (stride) setCount(1 + Math.max(0, Math.floor((last.top - first.top + 1) / stride)));
    }
    function schedule() {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(measure);
    }
    const observer = new MutationObserver(schedule);
    observer.observe(content, { subtree: true, childList: true, characterData: true, attributes: true });
    const resize = new ResizeObserver(schedule);
    resize.observe(content);
    document.fonts.addEventListener('loadingdone', schedule);
    measure();
    return () => {
      observer.disconnect();
      resize.disconnect();
      document.fonts.removeEventListener('loadingdone', schedule);
      cancelAnimationFrame(frame);
    };
  }, [paginated, cover, margins.top, margins.right, margins.bottom, margins.left, zoom]);

  useLayoutEffect(() => {
    const viewport = canvas.current!;
    function track() {
      const centre = viewport.getBoundingClientRect().top + viewport.clientHeight / 2;
      const start = viewport.querySelector('.sheet-step')!.getBoundingClientRect();
      setCurrent(Math.min(total, Math.max(1, 1 + Math.floor((centre - start.top) / start.height))));
    }
    const resize = new ResizeObserver(track);
    resize.observe(viewport);
    viewport.addEventListener('scroll', track);
    track();
    return () => {
      resize.disconnect();
      viewport.removeEventListener('scroll', track);
    };
  }, [total, zoom]);

  function go(page: number) {
    const viewport = canvas.current!;
    const sheet = viewport.querySelectorAll('.sheet-step')[page - 1];
    if (!sheet) return;
    const rect = sheet.getBoundingClientRect();
    viewport.scrollTo({ top: viewport.scrollTop + rect.top - viewport.getBoundingClientRect().top
      - Math.max(12, (viewport.clientHeight - rect.height) / 2) });
  }
  return { canvas, flow, style, zoom, paginated, total, current, go };
}
