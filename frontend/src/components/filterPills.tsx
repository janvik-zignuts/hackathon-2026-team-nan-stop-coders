'use client';

import { useId, useRef } from 'react';

import { useFlip } from '@/lib/motion/useFlip';
import { cn } from '@/lib/utils';

import { PillButton } from './pillButton';

type FilterPillsProps<V extends string> = {
  /** Names the group for screen readers, such as "Filter by status". */
  label: string;
  options: readonly { value: V; label: string }[];
  value: V;
  onValueChange: (value: V) => void;
  className?: string;
};

/** One choice from a few. The highlight slides to the new choice. */
export function FilterPills<V extends string>({
  label,
  options,
  value,
  onValueChange,
  className,
}: FilterPillsProps<V>) {
  const id = useId();
  const ref = useRef<HTMLDivElement>(null);
  const capture = useFlip(ref, value);

  return (
    <div ref={ref} role="group" aria-label={label} className={cn('isolate flex flex-wrap gap-2', className)}>
      {options.map((option) => {
        const isCurrent = option.value === value;
        return (
          <PillButton
            key={option.value}
            pressed={isCurrent}
            // The fill is the sliding highlight behind the text, so the button has none of its own.
            className={cn('relative duration-200 motion-reduce:transition-none', isCurrent && 'bg-transparent')}
            onClick={() => {
              if (isCurrent) return;
              capture();
              onValueChange(option.value);
            }}
          >
            {isCurrent && (
              <span aria-hidden data-flip-id={id} className="absolute -inset-px -z-10 rounded-full bg-primary" />
            )}
            {option.label}
          </PillButton>
        );
      })}
    </div>
  );
}
