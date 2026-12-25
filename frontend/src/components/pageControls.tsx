import { SelectField } from '@/components/selectField';
import { Button } from '@/components/ui/button';
import { ROWS_PER_PAGE } from '@/lib/pagination';

type PageControlsProps = {
  page: number;
  pageCount: number;
  onPageChange: (next: (page: number) => number) => void;
  /** With `onPageSizeChange`, adds "1–10 of 18" and a choice of rows per page. */
  total?: number;
  pageSize?: number;
  onPageSizeChange?: (pageSize: number) => void;
  pageSizeOptions?: readonly number[];
};

/** Previous and next buttons, which are not shown for a single page. */
export function PageControls({
  page,
  pageCount,
  onPageChange,
  total,
  pageSize,
  onPageSizeChange,
  pageSizeOptions = ROWS_PER_PAGE,
}: PageControlsProps) {
  const pages = pageCount > 1 && (
    <nav aria-label="Pages" className="ml-auto flex items-center gap-3">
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

  if (!total || !pageSize || !onPageSizeChange) return pages || null;

  // A size typed into the URL is listed too, so the field is never blank.
  const sizes = [...new Set([...pageSizeOptions, pageSize])].sort((a, b) => a - b);
  // A page past the end is about to be replaced by the last one.
  const first = Math.min((page - 1) * pageSize + 1, total);

  return (
    <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
      <p role="status" className="text-muted-foreground">
        {first}–{Math.min(page * pageSize, total)} of {total}
      </p>
      <SelectField
        label="Rows per page"
        options={sizes.map((size) => ({ value: String(size), label: String(size) }))}
        value={String(pageSize)}
        onValueChange={(value) => value && onPageSizeChange(Number(value))}
        containerClassName="w-auto flex-row items-center gap-3 *:w-auto [&>div]:w-24"
      />
      {pages}
    </div>
  );
}
