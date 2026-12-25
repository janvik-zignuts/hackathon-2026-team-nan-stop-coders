import type { ReactNode } from 'react';

import { KeyValueList } from '@/components/keyValueList';
import { Panel } from '@/components/panel';
import { cn } from '@/lib/utils';

const TONES = {
  success: 'bg-success text-success-foreground',
  waiting: 'bg-sun-soft text-sun-foreground',
  danger: 'bg-danger text-danger-foreground',
} as const;

type ResultViewProps = {
  tone: keyof typeof TONES;
  /** Decoration that repeats the title. */
  icon: ReactNode;
  title: string;
  description: string;
  details?: { label: string; value: ReactNode }[];
  actions?: ReactNode;
};

/** How a payment ended, as the whole page. */
export function ResultView({ tone, icon, title, description, details, actions }: ResultViewProps) {
  return (
    <section className="mx-auto flex w-full max-w-xl flex-col gap-6 py-2 md:py-6">
      <span
        aria-hidden
        className={cn('flex size-18 items-center justify-center rounded-full [&_svg]:size-9', TONES[tone])}
      >
        {icon}
      </span>
      <div role="status" className="space-y-2">
        <h1 className="wrap-break-word">{title}</h1>
        <p className="text-lg">{description}</p>
      </div>
      {details && (
        <Panel as="div" tone="muted">
          <KeyValueList items={details} />
        </Panel>
      )}
      {actions && <div className="flex flex-wrap gap-3">{actions}</div>}
    </section>
  );
}
