'use client';

import type { PDFPageProxy } from 'pdfjs-dist';
import { useEffect, useRef } from 'react';

/** Sharper than this costs much memory and shows nothing more. */
const MAX_PIXEL_RATIO = 2;

type PdfPageProps = { page: PDFPageProxy; scale: number; label: string };

/** One page: its picture, its text for selecting and screen readers, and its links. */
export function PdfPage({ page, scale, label }: PdfPageProps) {
  const ref = useRef<HTMLDivElement>(null);
  const { width, height } = page.getViewport({ scale });

  useEffect(() => {
    const host = ref.current;
    if (!host) return;
    let isStale = false;
    const viewport = page.getViewport({ scale });
    const ratio = Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO);

    // Drawn aside and swapped in when ready, so zooming does not flash a blank page.
    const canvas = document.createElement('canvas');
    canvas.width = Math.floor(viewport.width * ratio);
    canvas.height = Math.floor(viewport.height * ratio);
    canvas.className = 'absolute inset-0 size-full';
    canvas.setAttribute('aria-hidden', 'true');
    const task = page.render({
      canvas,
      viewport,
      transform: ratio === 1 ? undefined : [ratio, 0, 0, ratio, 0, 0],
    });

    const draw = async () => {
      const { TextLayer } = await import('pdfjs-dist/legacy/build/pdf.mjs');
      const text = document.createElement('div');
      text.className = 'pdf-text';
      text.style.setProperty('--total-scale-factor', String(scale));
      const [annotations] = await Promise.all([
        page.getAnnotations(),
        new TextLayer({ textContentSource: page.streamTextContent(), container: text, viewport }).render(),
        task.promise,
      ]);
      if (isStale) return;

      // `url` is only set by the library for addresses that are safe to open.
      const links = annotations.flatMap(({ url, rect }: { url?: string; rect: number[] }) => {
        if (!url) return [];
        const [x1, y1] = viewport.convertToViewportPoint(rect[0], rect[1]);
        const [x2, y2] = viewport.convertToViewportPoint(rect[2], rect[3]);
        const link = document.createElement('a');
        Object.assign(link, { href: url, target: '_blank', rel: 'noopener noreferrer' });
        link.setAttribute('aria-label', url);
        link.className = 'absolute rounded-sm focus-visible:outline-2 focus-visible:outline-ring';
        Object.assign(link.style, {
          left: `${Math.min(x1, x2)}px`,
          top: `${Math.min(y1, y2)}px`,
          width: `${Math.abs(x2 - x1)}px`,
          height: `${Math.abs(y2 - y1)}px`,
        });
        return [link];
      });
      host.replaceChildren(canvas, text, ...links);
    };
    // Stopped by a new zoom or by closing: there is nothing to tell.
    draw().catch(() => {});

    return () => {
      isStale = true;
      task.cancel();
    };
  }, [page, scale]);

  return (
    <div
      ref={ref}
      role="group"
      aria-label={label}
      data-page
      className="relative mx-auto shrink-0 overflow-hidden rounded-sm bg-white ring-1 ring-foreground/10"
      style={{ width, height }}
    />
  );
}
