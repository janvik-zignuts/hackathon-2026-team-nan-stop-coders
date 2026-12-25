import { useId } from 'react';

import { SelectBox } from '@/components/selectBox';
import { Button } from '@/components/ui/button';
import { getPageCount, PAGE_SIZES } from '@/lib/pagination';

type PageControlsProps = {
  page: number;
  pageSize: number;
  /** Rows on all pages together. undefined while loading. */
  total: number | undefined;
  onPageChange: (next: (page: number) => number) => void;
  onPageSizeChange: (pageSize: number) => void;
};

/** Rows per page, which rows are shown, and the previous and next buttons. Nothing is shown for an empty list. */
export function PageControls({ page, pageSize, total, onPageChange, onPageSizeChange }: PageControlsProps) {
  const id = useId();
  if (!total) return null;

  const pageCount = getPageCount(total, pageSize);
  const first = Math.min((page - 1) * pageSize + 1, total);
  const last = Math.min(page * pageSize, total);
  // The address may hold another size, such as ?page_size=25. It stays a choice while it is in use.
  const sizes = [...new Set([...PAGE_SIZES, pageSize])].sort((a, b) => a - b);

  return (
    <nav aria-label="Pages" className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
      <div className="flex items-center gap-3">
        <label htmlFor={id}>Rows per page</label>
        <SelectBox
          id={id}
          className="w-24"
          options={sizes.map((size) => ({ value: String(size), label: String(size) }))}
          value={String(pageSize)}
          onValueChange={(size) => onPageSizeChange(Number(size))}
        />
      </div>
      <p role="status" className="text-muted-foreground tabular-nums">
        {first}–{last} of {total}
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" variant="outline" disabled={page <= 1} onClick={() => onPageChange((value) => value - 1)}>
          Previous
        </Button>
        <span className="tabular-nums">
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
      </div>
    </nav>
  );
}
