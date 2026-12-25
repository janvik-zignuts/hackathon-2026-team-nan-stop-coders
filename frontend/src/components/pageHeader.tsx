import type { ReactNode } from 'react';

import { TextLink } from './textLink';

type PageHeaderProps = {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  /** The page above this one. */
  backLink?: { href: string; label: string };
};

/** The page's only h1, with room for its main action. */
export function PageHeader({ title, description, actions, backLink }: PageHeaderProps) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div className="min-w-0 space-y-1">
        {backLink && <TextLink href={backLink.href}>{backLink.label}</TextLink>}
        <h1 className="wrap-break-word">{title}</h1>
        {description && <p className="text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-3">{actions}</div>}
    </div>
  );
}
