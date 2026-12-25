import type { ComponentProps } from 'react';

import { cn } from '@/lib/utils';

const TONES = {
  default: 'bg-card',
  mint: 'border-secondary bg-secondary',
  sun: 'border-sun-soft bg-sun-soft',
  coral: 'border-coral-soft bg-coral-soft',
  muted: 'border-muted bg-muted',
} as const;

export type PanelTone = keyof typeof TONES;

type PanelProps = ComponentProps<'section'> & {
  tone?: PanelTone;
  as?: 'section' | 'article' | 'div' | 'aside';
};

/** The rounded card of the design. Its children stack with an even gap. */
export function Panel({ tone = 'default', as = 'section', className, ...props }: PanelProps) {
  const Element = as as 'section';
  return (
    <Element
      data-tinted={tone === 'default' ? undefined : ''}
      className={cn('group/panel flex min-w-0 flex-col gap-4 rounded-xl border p-5 panel:p-6', TONES[tone], className)}
      {...props}
    />
  );
}
