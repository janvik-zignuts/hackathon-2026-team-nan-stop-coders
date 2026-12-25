import { useId, type ReactNode } from 'react';

import { cn } from '@/lib/utils';

import { Panel, type PanelTone } from './panel';

type StatPanelProps = {
  title: string;
  value: ReactNode;
  /** Small text after the value, such as "of 100". */
  unit?: string;
  description?: ReactNode;
  tone?: PanelTone;
  /** Decoration beside the title. */
  icon?: ReactNode;
  /** Below the number, such as a ProgressBar. */
  children?: ReactNode;
  className?: string;
};

/** A widget with one large number and what it means. In a taller row, the number stays at the bottom. */
export function StatPanel({ title, value, unit, description, tone, icon, children, className }: StatPanelProps) {
  const id = useId();
  return (
    <Panel tone={tone} aria-labelledby={id} className={cn('justify-between', className)}>
      <div className="flex items-center gap-3">
        {icon && (
          // Tinted on a white card too. An unseen circle leaves the icon looking indented from the number below.
          <span
            aria-hidden
            className="flex size-9 shrink-0 items-center justify-center rounded-full bg-muted text-primary group-data-tinted/panel:bg-background group-data-tinted/panel:text-foreground [&_svg]:size-5"
          >
            {icon}
          </span>
        )}
        <h2 id={id} className="min-w-0 text-base md:text-base">
          {title}
        </h2>
      </div>
      <div className="flex flex-col gap-1">
        <p className="text-[2.5rem] leading-[1.05] font-extrabold tracking-[-0.02em] tabular-nums">
          {value}
          {unit && <span className="text-lg"> {unit}</span>}
        </p>
        {children}
        {description && <p>{description}</p>}
      </div>
    </Panel>
  );
}
