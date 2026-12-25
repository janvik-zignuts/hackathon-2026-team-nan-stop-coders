import { toast } from 'sonner';

// Problems stay longer than confirmations: they take more reading. Every one can also be closed by hand.
const PROBLEM_MS = 8000;

/**
 * The one way to show a passing notification. The look and the close button come from `components/ui/sonner.tsx`.
 * A notification disappears, so never put something a person must not miss only here.
 */
export const notify = {
  success: (message: string) => void toast.success(message),
  info: (message: string) => void toast.info(message),
  /** With an `id`, the same warning again replaces the one on the screen instead of adding another. */
  warning: (message: string, id?: string) => void toast.warning(message, { id, duration: PROBLEM_MS }),
  danger: (message: string) => void toast.error(message, { duration: PROBLEM_MS }),
};
