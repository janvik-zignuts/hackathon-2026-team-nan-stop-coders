import type { ReactNode } from 'react';

/** Quiet extra information next to a form or an action. For errors, use FormError or Alert. */
export function Note({ children }: { children: ReactNode }) {
  return <p className="rounded-lg bg-muted px-3.5 py-2.5">{children}</p>;
}
