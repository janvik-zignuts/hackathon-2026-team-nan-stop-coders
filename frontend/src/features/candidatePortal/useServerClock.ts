import { useEffect, useState } from 'react';

type Reading = {
  /** ISO, on the server's clock. */
  serverNow: string;
  deadlineAt: string;
  /** When the answer arrived, on this computer's clock. */
  receivedAt: number;
};

/** How far the server's clock is ahead of this computer's, in milliseconds. */
export const clockOffset = ({ serverNow, receivedAt }: Pick<Reading, 'serverNow' | 'receivedAt'>) =>
  Date.parse(serverNow) - receivedAt;

/** Seconds left until the deadline, never below 0. This computer's clock can be wrong, so the server's counts. */
export function useSecondsLeft({ serverNow, deadlineAt, receivedAt }: Reading): number {
  const [now, setNow] = useState(receivedAt);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const elapsed = Math.max(now, receivedAt) + clockOffset({ serverNow, receivedAt });
  return Math.max(0, Math.ceil((Date.parse(deadlineAt) - elapsed) / 1000));
}

/** "24:10", or "1:04:10" from an hour on. */
export function clockText(seconds: number): string {
  const two = (value: number) => String(value).padStart(2, '0');
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return hours ? `${hours}:${two(minutes)}:${two(seconds % 60)}` : `${minutes}:${two(seconds % 60)}`;
}
