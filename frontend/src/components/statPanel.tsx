import { useId, type ReactNode } from 'react';

import { Panel, type PanelTone } from './panel';

type StatPanelProps = {
  title: string;
  value: ReactNode;
  /** Small text after the value, such as "of 100". */
  unit?: string;
  description?: ReactNode;
  tone?: PanelTone;
};

/** One large number with what it means. */
export function StatPanel({ title, value, unit, description, tone }: StatPanelProps) {
  const id = useId();
  return (
    <Panel tone={tone} aria-labelledby={id} className="gap-1">
      <h2 id={id} className="text-base md:text-base">
        {title}
      </h2>
      <p className="text-[2.5rem] leading-[1.05] font-extrabold tracking-[-0.02em] tabular-nums">
        {value}
        {unit && <span className="text-lg"> {unit}</span>}
      </p>
      {description && <p>{description}</p>}
    </Panel>
  );
}
