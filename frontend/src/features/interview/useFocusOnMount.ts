import { useEffect, useRef } from 'react';

/**
 * For the heading of a step that replaces another one, so that keyboard and screen reader users start at its top.
 * Before the first click or key press the page has only just opened, and focus stays where the browser put it.
 * The element needs `tabIndex={-1}`.
 */
export function useFocusOnMount<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => {
    if (navigator.userActivation?.hasBeenActive !== false) ref.current?.focus();
  }, []);
  return ref;
}
