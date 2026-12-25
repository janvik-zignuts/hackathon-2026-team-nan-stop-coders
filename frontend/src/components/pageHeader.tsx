import type { ReactNode } from 'react';

import { TextLink } from './textLink';

type PageHeaderProps = {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  /** The page above this one. */
  backLink?: { href: string; label: string };
};

/** The page's only h1, with room for its main action. */
export function PageHeader({ title, description, actions, backLink }: PageHeaderProps) {
  return (
    <div className="flex flex-col gap-2">
      {backLink && (
        <TextLink href={backLink.href} className="self-start">
          {backLink.label}
        </TextLink>
      )}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0 flex-[1_1_18.75rem] space-y-1">
          <h1 className="break-words">{title}</h1>
          {description && <p className="text-lg text-muted-foreground">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-3">{actions}</div>}
      </div>
    </div>
  );
}
