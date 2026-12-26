import { cn } from '@/lib/utils';

type RoomSegmentProps<Value extends string> = {
  /** What the choice is about, for screen readers. */
  label: string;
  value: Value;
  options: readonly { value: Value; label: string }[];
  onChange: (value: Value) => void;
  className?: string;
};

/** Two or three choices in one pill, of which one is on. */
export function RoomSegment<Value extends string>(props: RoomSegmentProps<Value>) {
  const { label, value, options, onChange, className } = props;
  return (
    <div
      role="group"
      aria-label={label}
      className={cn('inline-flex gap-1 rounded-full border bg-background p-1 text-foreground', className)}
    >
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === value}
          className="min-h-11 min-w-11 rounded-full px-4 font-bold whitespace-nowrap transition-colors hover:bg-muted aria-pressed:bg-primary aria-pressed:text-primary-foreground max-sm:px-3"
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
