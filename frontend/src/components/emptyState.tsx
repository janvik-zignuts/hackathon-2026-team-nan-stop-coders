import { InboxIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { StatusArt } from '@/components/statusArt';

type EmptyStateProps = {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  /** Decoration that hints at what is missing. */
  icon?: ReactNode;
};

export function EmptyState({ title, description, actions, icon = <InboxIcon /> }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center gap-4 rounded-xl border bg-card px-6 py-12 text-center">
      <StatusArt icon={icon} />
      <div className="max-w-sm space-y-1">
        <h2 className="text-lg font-semibold">{title}</h2>
        {description && <p className="text-balance text-muted-foreground">{description}</p>}
      </div>
      {actions}
    </div>
  );
}
