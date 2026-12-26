import { ChevronDownIcon, FunnelIcon } from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';

type StatusFilterMenuProps<V extends string> = {
  /** Names the choices for screen readers, such as "Filter by status". */
  label: string;
  /** The choice with the value `all` counts as no filter. */
  options: readonly { value: V; label: string }[];
  value: V;
  onValueChange: (value: V) => void;
};

/** The button beside a search that holds the status filter of a list. A choice applies at once. */
export function StatusFilterMenu<V extends string>({ label, options, value, onValueChange }: StatusFilterMenuProps<V>) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button type="button" variant="outline" size="lg" />}>
        <FunnelIcon aria-hidden />
        Filter
        {value !== 'all' && (
          <Badge className="size-6 p-0 tabular-nums">
            1<span className="sr-only"> applied</span>
          </Badge>
        )}
        <ChevronDownIcon aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" aria-label={label} className="w-auto min-w-48">
        <DropdownMenuRadioGroup
          value={value}
          onValueChange={(next: V) => {
            if (next !== value) onValueChange(next);
          }}
        >
          {options.map((option) => (
            <DropdownMenuRadioItem key={option.value} value={option.value} closeOnClick className="min-h-11 px-3">
              {option.label}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
