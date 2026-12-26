import { reviewService } from './reviewService';

/**
 * False when it could not be saved. It runs after the time or the decision is saved, so it must not turn that into
 * an error: a second try would decide twice. Undefined: the team had no choice, so the round decides.
 */
export const trySetProctoring = (id: string, isProctored: boolean | undefined): Promise<boolean> =>
  isProctored === undefined
    ? Promise.resolve(true)
    : reviewService.setProctoring(id, isProctored).then(
        () => true,
        () => false,
      );
