import { createContext, useContext, useState } from 'react';
import { NodeViewWrapper, type NodeViewProps } from '@tiptap/react';
import { getApiBase, type DocumentDraft } from '@/api/client';

export const PictureContext = createContext<{ project: string; images: DocumentDraft['images'] }>({
  project: '', images: [],
});

export function ReportFigure({ node, selected }: NodeViewProps) {
  const { project, images } = useContext(PictureContext);
  const { imageId, caption, widthMm } = node.attrs;
  const item = images.find(image => (image.image_id ?? image.id) === imageId);
  const name = String(item?.filename || String(item?.path ?? '').split(/[\\/]/).pop() || '');
  const src = /^[^/\\]+\.(png|jpe?g)$/i.test(name)
    ? getApiBase() + '/storage/projects/' + encodeURIComponent(project) + '/images/' + encodeURIComponent(name) : '';
  const [failed, setFailed] = useState('');
  return <NodeViewWrapper as="figure" contentEditable={false} className={selected ? 'ProseMirror-selectednode' : ''}>
    {src && failed !== src
      ? <img src={src} alt={caption || 'Изображение'} draggable={false}
          style={{ width: (widthMm || 120) + 'mm' }} onError={() => setFailed(src)} />
      : <span className="block text-sm text-red-700">Изображение недоступно</span>}
    <figcaption>{caption || 'Изображение'}</figcaption>
  </NodeViewWrapper>;
}
