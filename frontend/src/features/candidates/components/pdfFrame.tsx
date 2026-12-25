/** Asks the browser's PDF viewer to hide its bar, with download and print, and to fit the page to the width. */
const VIEW_ONLY = '#toolbar=0&navpanes=0&view=FitH';

/** A resume to read on the page. `url` must open in the browser: a download link would save the file instead. */
export function PdfFrame({ url, title }: { url: string; title: string }) {
  return <iframe src={`${url}${VIEW_ONLY}`} title={title} className="h-[70dvh] w-full rounded-xl border bg-muted" />;
}
