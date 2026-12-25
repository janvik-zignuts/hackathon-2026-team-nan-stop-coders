import { useEffect, useState } from 'react';

type Primitive = string | number | boolean | null | undefined;

/**
 * Returns `value` once it has stopped changing for `ms`. Bind the input to the live value and send this one
 * to the request. Primitives only: an object created during render would restart the timer forever.
 */
export function useDebouncedValue<T extends Primitive>(value: T, ms = 300): T {
  const [debounced, setDebounced] = useState(value);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);

  return debounced;
}
