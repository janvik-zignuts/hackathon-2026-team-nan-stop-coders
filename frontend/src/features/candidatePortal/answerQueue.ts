import { ApiError } from '@/lib/api/errors';

export type SaveState = 'saving' | 'saved' | 'failed';

const RETRY_MS = 4000;

/** Trying again can help: the network, the server or too many requests, not an answer the server refuses. */
const canRetry = (error: unknown) =>
  !(error instanceof ApiError) || error.status === 0 || error.status === 429 || error.status >= 500;

/**
 * Saves each answer, or other work, shortly after the last key press. One request at a time for each question, so that an older
 * text never lands after a newer one. A failed save is tried again until it works.
 */
export class AnswerQueue<V extends object> {
  private waiting = new Map<string, V>();
  private timers = new Map<string, ReturnType<typeof setTimeout>>();
  private running = new Map<string, Promise<void>>();

  constructor(
    private readonly send: (id: string, value: V) => Promise<unknown>,
    private readonly onChange: (state: SaveState) => void,
    private readonly typingMs = 800,
  ) {}

  /** `isTyping`: wait for a pause. A choice is saved at once. */
  put(questionId: string, value: V, isTyping: boolean) {
    this.waiting.set(questionId, value);
    this.onChange('saving');
    this.schedule(questionId, isTyping ? this.typingMs : 0);
  }

  /** Saves everything now. Throws when an answer could not be saved. */
  async flush() {
    for (const timer of this.timers.values()) clearTimeout(timer);
    this.timers.clear();
    await Promise.all([...new Set([...this.waiting.keys(), ...this.running.keys()])].map((id) => this.save(id)));
  }

  private schedule(questionId: string, ms: number) {
    clearTimeout(this.timers.get(questionId));
    this.timers.set(
      questionId,
      setTimeout(() => {
        this.timers.delete(questionId);
        // The state already says that it failed.
        this.save(questionId).catch(() => {});
      }, ms),
    );
  }

  private async save(questionId: string): Promise<void> {
    const current = this.running.get(questionId);
    if (current) {
      // A failure of the earlier text does not matter when a newer one is waiting.
      await current.catch((error) => {
        if (!this.waiting.has(questionId)) throw error;
      });
      return this.save(questionId);
    }
    const value = this.waiting.get(questionId);
    if (!value) return;

    this.waiting.delete(questionId);
    const request = this.send(questionId, value).then(
      () => {
        this.running.delete(questionId);
        if (!this.waiting.size && !this.running.size) this.onChange('saved');
      },
      (error: unknown) => {
        this.running.delete(questionId);
        this.onChange('failed');
        if (canRetry(error)) {
          if (!this.waiting.has(questionId)) this.waiting.set(questionId, value);
          if (!this.timers.has(questionId)) this.schedule(questionId, RETRY_MS);
        }
        throw error;
      },
    );
    this.running.set(questionId, request);
    return request;
  }
}
