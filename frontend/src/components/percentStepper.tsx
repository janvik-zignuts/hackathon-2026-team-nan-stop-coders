import { MinusIcon, PlusIcon } from 'lucide-react';

import { Button } from '@/components/ui/button';

type PercentStepperProps = {
  /** What is being changed, such as "Interview weight". */
  label: string;
  value: number;
  onValueChange: (value: number) => void;
  step?: number;
  min?: number;
  max?: number;
};

export function PercentStepper({ label, value, onValueChange, step = 5, min = 0, max = 100 }: PercentStepperProps) {
  return (
    <div role="group" aria-label={label} className="flex items-center gap-2">
      <Button
        type="button"
        variant="outline"
        size="icon"
        aria-label={`Lower ${label}`}
        disabled={value <= min}
        onClick={() => onValueChange(Math.max(min, value - step))}
      >
        <MinusIcon aria-hidden />
      </Button>
      <span aria-live="polite" className="min-w-14 text-center text-lg font-extrabold tabular-nums">
        {value}%
      </span>
      <Button
        type="button"
        variant="outline"
        size="icon"
        aria-label={`Raise ${label}`}
        disabled={value >= max}
        onClick={() => onValueChange(Math.min(max, value + step))}
      >
        <PlusIcon aria-hidden />
      </Button>
    </div>
  );
}
