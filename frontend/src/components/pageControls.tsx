import { ChevronLeftIcon, ChevronRightIcon, EllipsisIcon } from 'lucide-react';
import { useId, type ReactNode } from 'react';

import { SelectBox } from '@/components/selectBox';
import { Button } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { getPageCount, getPageItems, PAGE_SIZES } from '@/lib/pagination';
import { cn } from '@/lib/utils';

type PageControlsProps = {
  page: number;
  pageSize: number;
  /** Rows on all pages together. undefined while loading. */
  total: number | undefined;
  onPageChange: (next: (page: number) => number) => void;
  /** Go back to page 1 as well: the old page number points at different rows. */
  onPageSizeChange: (pageSize: number) => void;
};

/**
 * Which rows are shown, rows per page and the page buttons. A narrow area, such as a phone or a side panel, shows
 * "Page 2 of 9" in place of the numbers. Nothing is shown for an empty list.
 */
export function PageControls({ page, pageSize, total, onPageChange, onPageSizeChange }: PageControlsProps) {
  const id = useId();
  if (!total) return null;

  // Deleting the last row of the last page leaves a page past the end. Previous still leads back from it.
  const pageCount = Math.max(page, getPageCount(total, pageSize));
  const first = Math.min((page - 1) * pageSize + 1, total);
  const last = Math.min(page * pageSize, total);
  // The address may hold another size, such as ?page_size=25. It stays a choice while it is in use.
  const sizes = [...new Set([...PAGE_SIZES, pageSize])].sort((a, b) => a - b);

  return (
    <nav
      aria-label="Pages"
      className="@container flex w-full flex-wrap items-center justify-between gap-x-6 gap-y-3 text-sm"
    >
      <div className="flex w-full flex-wrap items-center justify-between gap-x-6 gap-y-2 @md:w-auto">
        <p role="status" className="text-muted-foreground tabular-nums">
          <span className="font-bold text-foreground">
            {first}–{last}
          </span>{' '}
          of {total}
        </p>
        <div className="flex items-center gap-2">
          <label htmlFor={id} className="text-muted-foreground">
            Rows per page
          </label>
          <SelectBox
            id={id}
            className="w-20 rounded-full text-sm data-[size=default]:h-11 @md:data-[size=default]:h-10"
            options={sizes.map((size) => ({ value: String(size), label: String(size) }))}
            value={String(pageSize)}
            onValueChange={(size) => onPageSizeChange(Number(size))}
          />
        </div>
      </div>

      {pageCount > 1 && (
        <div className="flex w-full items-center justify-between gap-1 @md:ml-auto @md:w-auto">
          <StepButton
            label="Previous page"
            icon={<ChevronLeftIcon />}
            disabled={page <= 1}
            onClick={() => onPageChange((value) => value - 1)}
          />
          <span className="tabular-nums @md:hidden">
            Page <span className="font-bold">{page}</span> of {pageCount}
          </span>
          <ul className="hidden items-center gap-1 @md:flex">
            {getPageItems(page, pageCount).map((item) => (
              <li key={item}>
                {typeof item === 'number' ? (
                  <PageButton page={item} isCurrent={item === page} onClick={() => onPageChange(() => item)} />
                ) : (
                  <span aria-hidden="true" className="grid size-10 place-items-center text-muted-foreground">
                    <EllipsisIcon className="size-4" />
                  </span>
                )}
              </li>
            ))}
          </ul>
          <StepButton
            label="Next page"
            icon={<ChevronRightIcon />}
            disabled={page >= pageCount}
            onClick={() => onPageChange((value) => value + 1)}
          />
        </div>
      )}
    </nav>
  );
}

type PageButtonProps = { page: number; isCurrent: boolean; onClick: () => void };

function PageButton({ page, isCurrent, onClick }: PageButtonProps) {
  return (
    <Button
      type="button"
      variant="ghost"
      aria-label={`Page ${page}`}
      aria-current={isCurrent ? 'page' : undefined}
      className={cn(
        'min-h-10 min-w-10 px-2 text-sm tabular-nums',
        isCurrent
          ? 'bg-sun-soft text-sun-foreground hover:bg-sun-soft hover:text-sun-foreground forced-colors:underline'
          : 'font-normal text-foreground hover:text-foreground',
      )}
      // The current page stays focusable, but choosing it again would only repeat the request.
      onClick={isCurrent ? undefined : onClick}
    >
      {page}
    </Button>
  );
}

type StepButtonProps = { label: string; icon: ReactNode; disabled: boolean; onClick: () => void };

function StepButton({ label, icon, disabled, onClick }: StepButtonProps) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label={label}
            className="@md:size-10"
            disabled={disabled}
            // Reaching the first or last page must not drop the keyboard focus.
            focusableWhenDisabled
            onClick={onClick}
          />
        }
      >
        {icon}
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  );
}
