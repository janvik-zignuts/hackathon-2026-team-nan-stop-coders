'use client';

import { MinusIcon, MoveHorizontalIcon, PlusIcon } from 'lucide-react';
import type { PDFPageProxy } from 'pdfjs-dist';
import { useEffect, useRef, useState, type UIEvent } from 'react';

import { PdfPage } from '@/components/pdfPage';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';

/** 1 is the page as wide as the viewer. */
const ZOOM = { min: 0.5, max: 3, step: 0.25 };
/** Space around the pages, both sides together. */
const GUTTER = 32;

type PdfViewerProps = {
  /** Must open in the browser: a download link would save the file instead. */
  url: string;
  title: string;
  /** Sets the height. */
  className?: string;
};

/** A PDF to read on the page, without download or print. */
export function PdfViewer(props: PdfViewerProps) {
  // Another file starts again from the top, at the normal size.
  return <Viewer key={props.url} {...props} />;
}

function Viewer({ url, title, className }: PdfViewerProps) {
  const scroller = useRef<HTMLDivElement>(null);
  const [pages, setPages] = useState<PDFPageProxy[] | null>(null);
  const [hasFailed, setHasFailed] = useState(false);
  const [width, setWidth] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [current, setCurrent] = useState(1);

  useEffect(() => {
    let isStale = false;
    let stop: (() => Promise<void>) | undefined;
    const load = async () => {
      // Loaded here: the library needs the browser, and only those who open a file should download it.
      const pdfjs = await import('pdfjs-dist/legacy/build/pdf.mjs');
      pdfjs.GlobalWorkerOptions.workerSrc = new URL(
        'pdfjs-dist/legacy/build/pdf.worker.min.mjs',
        import.meta.url,
      ).toString();
      if (isStale) return;
      const task = pdfjs.getDocument({
        url,
        wasmUrl: '/pdfjs/wasm/',
        cMapUrl: '/pdfjs/cmaps/',
        standardFontDataUrl: '/pdfjs/standard_fonts/',
      });
      stop = () => task.destroy();
      const document = await task.promise;
      const all = await Promise.all(Array.from({ length: document.numPages }, (_, i) => document.getPage(i + 1)));
      if (!isStale) setPages(all);
    };
    load().catch(() => {
      if (!isStale) setHasFailed(true);
    });
    return () => {
      isStale = true;
      void stop?.();
      setPages(null);
    };
  }, [url]);

  useEffect(() => {
    const element = scroller.current;
    if (!element) return;
    const observer = new ResizeObserver(() => setWidth(element.clientWidth));
    observer.observe(element);
    return () => observer.disconnect();
  }, [hasFailed]);

  // Such as a storage that does not let this page read the file. The browser's own viewer still can.
  if (hasFailed) {
    return (
      <iframe
        src={`${url}#toolbar=0&navpanes=0&view=FitH`}
        title={title}
        className={cn('h-[70dvh] w-full rounded-xl border bg-muted', className)}
      />
    );
  }

  const fit = pages && width > GUTTER ? (width - GUTTER) / pages[0].getViewport({ scale: 1 }).width : 0;

  const showCurrent = ({ currentTarget }: UIEvent<HTMLDivElement>) => {
    const line = currentTarget.getBoundingClientRect().top + currentTarget.clientHeight / 3;
    const tops = [...currentTarget.querySelectorAll('[data-page]')].map((page) => page.getBoundingClientRect().top);
    setCurrent(Math.max(tops.filter((top) => top <= line).length, 1));
  };

  return (
    <div className={cn('flex h-[70dvh] min-h-64 flex-col overflow-hidden rounded-xl border', className)}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b bg-card px-3 py-1.5">
        <p role="status" className="text-sm font-bold text-muted-foreground tabular-nums">
          {pages ? `Page ${current} of ${pages.length}` : 'Opening the file…'}
        </p>
        <div role="group" aria-label="Zoom" className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Zoom out"
            disabled={!pages || zoom <= ZOOM.min}
            onClick={() => setZoom(Math.max(zoom - ZOOM.step, ZOOM.min))}
          >
            <MinusIcon aria-hidden />
          </Button>
          <span className="w-14 text-center text-sm font-bold tabular-nums">{Math.round(zoom * 100)}%</span>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Zoom in"
            disabled={!pages || zoom >= ZOOM.max}
            onClick={() => setZoom(Math.min(zoom + ZOOM.step, ZOOM.max))}
          >
            <PlusIcon aria-hidden />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Fit to width"
            disabled={!pages || zoom === 1}
            onClick={() => setZoom(1)}
          >
            <MoveHorizontalIcon aria-hidden />
          </Button>
        </div>
      </div>
      <div
        ref={scroller}
        role="region"
        aria-label={title}
        tabIndex={0}
        onScroll={showCurrent}
        // The room for the scrollbar is always kept, so that the pages do not resize when it appears.
        className="min-h-0 flex-1 [scrollbar-gutter:stable] overflow-auto bg-muted p-4"
      >
        {pages && fit > 0 ? (
          // As wide as the widest page, so a zoomed page can be scrolled to both of its edges.
          <div className="flex w-max min-w-full flex-col gap-4">
            {pages.map((page, index) => (
              <PdfPage
                key={page.pageNumber}
                page={page}
                scale={fit * zoom}
                label={`Page ${index + 1} of ${pages.length}`}
              />
            ))}
          </div>
        ) : (
          <Skeleton className="h-full motion-reduce:animate-none" />
        )}
      </div>
    </div>
  );
}
