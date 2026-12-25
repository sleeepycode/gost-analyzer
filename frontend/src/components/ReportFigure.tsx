import { createContext, useContext, useEffect, useState } from 'react';
import { NodeViewWrapper, type NodeViewProps } from '@tiptap/react';
import { apiFetch, getApiBase, type DocumentDraft } from '@/api/client';

export const PictureContext = createContext<{ project: string; images: DocumentDraft['images'] }>({
  project: '', images: [],
});

export function ReportFigure({ node, selected }: NodeViewProps) {
  const { project, images } = useContext(PictureContext);
  const { imageId, caption, widthMm } = node.attrs;
  const item = images.find(image => (image.image_id ?? image.id) === imageId);
  const name = String(item?.filename || String(item?.path ?? '').split(/[\\/]/).pop() || '');
  const src = /^[^/\\]+\.(png|jpe?g)$/i.test(name)
    ? getApiBase() + '/projects/' + encodeURIComponent(project) + '/images/' + encodeURIComponent(name) : '';
  const [image, setImage] = useState<{ src: string; url: string }>();
  useEffect(() => {
    if (!src) return;
    const controller = new AbortController();
    let url = '';
    apiFetch(src, { signal: controller.signal, cache: 'no-store' })
      .then(response => {
        if (!response.ok) throw new Error('Изображение недоступно');
        return response.blob();
      })
      .then(blob => {
        if (controller.signal.aborted) return;
        url = URL.createObjectURL(blob);
        setImage({ src, url });
      })
      .catch(() => {
        if (!controller.signal.aborted) setImage({ src, url: '' });
      });
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [src]);
  return <NodeViewWrapper as="figure" contentEditable={false} className={selected ? 'ProseMirror-selectednode' : ''}>
    {src && image?.src !== src ? <span>Загрузка изображения…</span>
      : image?.url && image.src === src ? <img src={image.url} alt={caption || 'Изображение'} draggable={false}
          style={{ width: (widthMm || 120) + 'mm' }} onError={() => setImage({ src, url: '' })} />
      : <span className="block text-sm text-red-700">Изображение недоступно</span>}
    <figcaption>{caption || 'Изображение'}</figcaption>
  </NodeViewWrapper>;
}
