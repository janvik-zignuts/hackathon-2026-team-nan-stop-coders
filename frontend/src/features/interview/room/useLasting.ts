import { useEffect, useState } from 'react';

/** True once `isActive` has been true for `ms` without a break. */
export function useLasting(isActive: boolean, ms: number): boolean {
  const [hasLasted, setHasLasted] = useState(false);
  useEffect(() => {
    if (!isActive) return;
    const timer = setTimeout(() => setHasLasted(true), ms);
    return () => {
      clearTimeout(timer);
      setHasLasted(false);
    };
  }, [isActive, ms]);
  return isActive && hasLasted;
}
