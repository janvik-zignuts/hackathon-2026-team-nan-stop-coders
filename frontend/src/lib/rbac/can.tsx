'use client';

import type { ReactNode } from 'react';

import type { AccessRule } from './access';
import { usePermissions } from './usePermissions';

type CanProps = AccessRule & {
  children: ReactNode;
  /** Shown instead when access is refused. */
  fallback?: ReactNode;
};

/** Hides part of a page: `<Can permissions={['campaigns.create']}>`. Presentation only; the API decides access. */
export function Can({ children, fallback = null, ...rule }: CanProps) {
  const { canAccess } = usePermissions();
  return canAccess(rule) ? children : fallback;
}
