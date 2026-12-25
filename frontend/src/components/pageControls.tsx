import { Button } from '@/components/ui/button';

type PageControlsProps = {
  page: number;
  pageCount: number;
  onPageChange: (next: (page: number) => number) => void;
};

/** Previous and next buttons. Nothing is shown for a single page. */
export function PageControls({ page, pageCount, onPageChange }: PageControlsProps) {
  if (pageCount <= 1) return null;
  return (
    <nav aria-label="Pages" className="flex items-center justify-end gap-3">
      <Button type="button" variant="outline" disabled={page <= 1} onClick={() => onPageChange((value) => value - 1)}>
        Previous
      </Button>
      <span>
        Page {page} of {pageCount}
      </span>
      <Button
        type="button"
        variant="outline"
        disabled={page >= pageCount}
        onClick={() => onPageChange((value) => value + 1)}
      >
        Next
      </Button>
    </nav>
  );
}
