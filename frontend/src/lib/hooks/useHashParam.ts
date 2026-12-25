import { useSyncExternalStore } from 'react';

const subscribe = (onChange: () => void) => {
  window.addEventListener('hashchange', onChange);
  return () => window.removeEventListener('hashchange', onChange);
};

/**
 * Reads a value from the part of the address after `#`, such as `/join#token=abc`. Browsers never send that part
 * to a server, so secrets in it stay out of logs.
 * undefined: not known yet, because the server cannot see it. null: the address has no such value.
 */
export const useHashParam = (name: string) =>
  useSyncExternalStore<string | null | undefined>(
    subscribe,
    () => new URLSearchParams(window.location.hash.slice(1)).get(name),
    () => undefined,
  );
