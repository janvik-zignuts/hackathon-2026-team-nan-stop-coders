import type { ReactNode } from 'react';

import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

type AuthHeaderProps = {
  title: string;
  description?: ReactNode;
  /** Short context above the title, such as who an invite is for. */
  badge?: string;
  /** Set it when this replaces what the person was using, so that screen readers announce the change. */
  hasFocus?: boolean;
  isCentred?: boolean;
};

// Outside the component, so React calls it once and not on every render.
const focusOnMount = (heading: HTMLHeadingElement | null) => heading?.focus();

/** The title of a signed-out page, above its form. */
export function AuthHeader({ title, description, badge, hasFocus = false, isCentred = false }: AuthHeaderProps) {
  return (
    <div className={cn('flex flex-col gap-2 wrap-anywhere', isCentred ? 'items-center text-center' : 'items-start')}>
      {badge && (
        <Badge variant="secondary" className="text-start whitespace-normal">
          {badge}
        </Badge>
      )}
      <h1 {...(hasFocus && { ref: focusOnMount, tabIndex: -1 })} className="outline-none">
        {title}
      </h1>
      {description && <p className="text-muted-foreground">{description}</p>}
    </div>
  );
}
