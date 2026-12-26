'use client';

import { Fragment, useLayoutEffect, useState, type ReactNode } from 'react';

/**
 * Next keeps a page, with everything typed on it, after it is left. Inside this, coming back starts blank. For
 * screens that add something new.
 */
export function FreshOnReturn({ children }: { children: ReactNode }) {
  const [visit, setVisit] = useState(0);
  // The clean-up runs as the page is hidden.
  useLayoutEffect(() => () => setVisit((current) => current + 1), []);
  return <Fragment key={visit}>{children}</Fragment>;
}
