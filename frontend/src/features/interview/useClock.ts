import { useEffect, useState } from 'react';

const SECOND = 1000;

/** The time now, updated every second. `offsetMs` corrects a computer whose clock is wrong. */
export function useClock(offsetMs = 0): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), SECOND);
    return () => clearInterval(timer);
  }, []);
  return now + offsetMs;
}
