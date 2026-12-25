import type { ReactNode } from 'react';

import { Panel } from './panel';

type EmptyStateProps = { title: string; description?: ReactNode; actions?: ReactNode };

export function EmptyState({ title, description, actions }: EmptyStateProps) {
  return (
    <Panel as="div" tone="muted" className="items-start">
      <div className="space-y-1">
        <h2 className="text-xl md:text-xl">{title}</h2>
        {description && <p>{description}</p>}
      </div>
      {actions}
    </Panel>
  );
}
