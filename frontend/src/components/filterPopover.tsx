import { ChevronDownIcon, FunnelIcon, XIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Popover, PopoverClose, PopoverContent, PopoverTitle, PopoverTrigger } from '@/components/ui/popover';

type FilterPopoverProps = {
  /** How many filters differ from their starting value. */
  activeCount: number;
  onClear: () => void;
  /** The filter fields, laid out in two columns. */
  children: ReactNode;
  /** A yes or no filter, shown beside the Clear and Done buttons. */
  toggle?: ReactNode;
};

/** The button beside a search that holds every filter of a list. A choice applies at once. */
export function FilterPopover({ activeCount, onClear, children, toggle }: FilterPopoverProps) {
  return (
    <Popover>
      <PopoverTrigger render={<Button type="button" variant="outline" size="lg" />}>
        <FunnelIcon aria-hidden />
        Filter
        {activeCount > 0 && (
          <Badge className="size-6 p-0 tabular-nums">
            {activeCount}
            <span className="sr-only"> applied</span>
          </Badge>
        )}
        <ChevronDownIcon aria-hidden />
      </PopoverTrigger>
      <PopoverContent sideOffset={8} collisionPadding={16} className="flex w-80 flex-col gap-3 rounded-lg p-4 sm:w-112">
        <PopoverTitle>Filters</PopoverTitle>
        <div className="grid gap-3 sm:grid-cols-2">{children}</div>
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t pt-3">
          {toggle}
          <div className="ml-auto flex gap-2">
            <Button type="button" variant="ghost" disabled={activeCount === 0} focusableWhenDisabled onClick={onClear}>
              Clear
            </Button>
            <PopoverClose render={<Button type="button" />}>Done</PopoverClose>
          </div>
        </div>
        {/* Last in the page, so that opening focuses the first filter and not this button. */}
        <PopoverClose render={<Button type="button" variant="ghost" size="icon" className="absolute top-2 right-2" />}>
          <XIcon aria-hidden />
          <span className="sr-only">Close</span>
        </PopoverClose>
      </PopoverContent>
    </Popover>
  );
}
