'use client';

import { AsyncContent } from '@/components/asyncContent';
import { PdfViewer } from '@/components/pdfViewer';
import { Skeleton } from '@/components/ui/skeleton';

import { useReadingPreview } from '../api/hooks/useReadingPreview';

type ResumePreviewProps = {
  readingId: string;
  filename: string;
  /** A Word file has nothing to show before it is read. */
  isWaiting: boolean;
  /** Sets the height of a PDF. */
  className?: string;
};

/** An uploaded resume, before the person is saved. Render it only when someone opens the file. */
export function ResumePreview({ readingId, filename, isWaiting, className }: ResumePreviewProps) {
  const canShow = !isWaiting || /\.pdf$/i.test(filename);
  const preview = useReadingPreview(readingId, canShow);

  if (!canShow) return <p role="status">The preview shows here when the file is read.</p>;
  return (
    <AsyncContent
      // While it loads again, the link of the earlier answer may no longer work.
      data={preview.isFetching ? undefined : preview.data}
      error={preview.isFetching ? null : preview.error}
      onRetry={() => void preview.refetch()}
      loadingLabel="Opening the resume…"
      skeleton={<Skeleton className="h-[70dvh] rounded-xl motion-reduce:animate-none" />}
    >
      {({ kind, url, text }) => {
        if (kind === 'pdf' && url) {
          return <PdfViewer url={url} title={`Resume ${filename}`} className={className} />;
        }
        if (kind === 'text') {
          return (
            <div
              role="region"
              aria-label={`Text of ${filename}`}
              tabIndex={0}
              className="max-h-[70dvh] overflow-y-auto rounded-xl border bg-card p-5 wrap-anywhere whitespace-pre-wrap"
            >
              {text}
            </div>
          );
        }
        return <p>No preview is available for this file.</p>;
      }}
    </AsyncContent>
  );
}
