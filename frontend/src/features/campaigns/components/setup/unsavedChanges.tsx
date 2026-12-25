'use client';

import { createContext, useContext, useEffect, useId } from 'react';

/** Which editors on the screen hold something that is not saved yet. */
export const UnsavedContext = createContext<Set<string>>(new Set());

export function useUnsavedChanges(isDirty: boolean) {
  const editors = useContext(UnsavedContext);
  const id = useId();

  useEffect(() => {
    if (!isDirty) return;
    editors.add(id);
    // Closing or reloading the tab asks first.
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => {
      editors.delete(id);
      window.removeEventListener('beforeunload', warn);
    };
  }, [isDirty, editors, id]);
}
