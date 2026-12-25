import type { ReactNode } from 'react';

import { Checkbox } from '@/components/ui/checkbox';
import { Switch } from '@/components/ui/switch';
import { cn } from '@/lib/utils';

type CheckRowProps = {
  label: ReactNode;
  description?: ReactNode;
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  disabled?: boolean;
  /** `switch` for something that is on or off; a checkbox for a choice from a list. */
  control?: 'checkbox' | 'switch';
};

/** One choice as a row that can be pressed anywhere. */
export function CheckRow({ label, description, control = 'checkbox', disabled, ...props }: CheckRowProps) {
  const Control = control === 'switch' ? Switch : Checkbox;
  return (
    <label
      className={cn(
        'flex min-h-11 items-center gap-3 rounded-lg border bg-card px-3 py-2',
        control === 'switch' && 'justify-between',
        disabled ? 'opacity-60' : 'cursor-pointer hover:bg-muted',
      )}
    >
      {control === 'checkbox' && <Control disabled={disabled} {...props} />}
      <span className="min-w-0">
        <span className="block font-bold wrap-break-word">{label}</span>
        {description && <span className="block text-sm text-muted-foreground">{description}</span>}
      </span>
      {control === 'switch' && <Control disabled={disabled} {...props} />}
    </label>
  );
}
