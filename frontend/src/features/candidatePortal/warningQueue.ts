import { ApiError } from '@/lib/api/errors';

import type { WarningInput } from './types';

const SEND_AFTER_MS = 2000;
const RETRY_MS = 10_000;
/** The most the server takes at once. */
const MAX_ITEMS = 50;

/**
 * Warnings wait in the tab's own storage until the server has them, so a reload or a lost connection loses none.
 * The server ignores one it already has, so sending twice does no harm.
 */
export class WarningQueue {
  private readonly key: string;
  private items: WarningInput[];
  private timer: ReturnType<typeof setTimeout> | undefined;
  private sending: Promise<void> | undefined;

  constructor(
    attemptId: string,
    private readonly send: (items: WarningInput[]) => Promise<unknown>,
  ) {
    this.key = `verviq-warnings-${attemptId}`;
    this.items = this.read();
  }

  add(warning: Omit<WarningInput, 'client_id'>) {
    // `crypto.randomUUID` is missing on a page without https, such as a test address on the local network.
    const id = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
    this.items.push({ ...warning, client_id: id });
    this.write();
    this.schedule(SEND_AFTER_MS);
  }

  /** Never throws: a warning that cannot be sent must not stop the candidate from finishing. */
  flush(): Promise<void> {
    clearTimeout(this.timer);
    this.sending ??= this.sendAll().finally(() => {
      this.sending = undefined;
    });
    return this.sending;
  }

  private async sendAll() {
    while (this.items.length) {
      const batch = this.items.slice(0, MAX_ITEMS);
      try {
        await this.send(batch);
      } catch (error) {
        const isRefused =
          error instanceof ApiError && error.status >= 400 && error.status < 500 && error.status !== 429;
        if (!isRefused) return this.schedule(RETRY_MS);
        // The step is over, or the server does not take these. Asking again would not change that.
      }
      const sent = new Set(batch.map((item) => item.client_id));
      this.items = this.items.filter((item) => !sent.has(item.client_id));
      this.write();
    }
  }

  private schedule(ms: number) {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.flush(), ms);
  }

  private read(): WarningInput[] {
    try {
      const saved: unknown = JSON.parse(sessionStorage.getItem(this.key) ?? '[]');
      return Array.isArray(saved) ? (saved as WarningInput[]) : [];
    } catch {
      return [];
    }
  }

  private write() {
    try {
      if (this.items.length) sessionStorage.setItem(this.key, JSON.stringify(this.items));
      else sessionStorage.removeItem(this.key);
    } catch {
      // Storage is off or full. The warnings still wait in memory.
    }
  }
}
