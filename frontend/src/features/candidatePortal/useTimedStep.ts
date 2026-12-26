import { useEffect, useEffectEvent } from 'react';

import { useLeaveLimit } from '@/lib/hooks/useLeaveLimit';
import { useScreenLock } from '@/lib/hooks/useScreenLock';
import { notify } from '@/lib/notify';

import { useReloadAttempt } from './api/hooks/useReloadAttempt';
import { useSendWarnings } from './api/hooks/useSendWarnings';
import { useSubmitAttempt } from './api/hooks/useSubmitAttempt';
import { errorText } from './display';
import type { AttemptSummary } from './types';
import { useCameraChecks } from './useCameraChecks';
import { useScreenChecks } from './useScreenChecks';
import { clockOffset, useSecondsLeft } from './useServerClock';

type TimedStepOptions = {
  attempt: AttemptSummary;
  /** When `attempt` arrived, on this computer's clock. */
  receivedAt: number;
  /** Where the candidate is, such as "Question 3". Goes with every note. */
  place: string;
  /** False when there is nothing to protect, such as a test without questions. */
  isReady?: boolean;
  /** Full screen only, and a limit on leaving. Off when the step needs other programs. */
  isStrict?: boolean;
  /** Saves what is still waiting. Runs before the step is submitted. */
  save: () => Promise<unknown>;
};

/**
 * What a test and a work task share: a clock that never pauses, the checks of the monitoring notice, and handing in
 * by the person, at the end of the time or after leaving too often.
 */
export function useTimedStep({ attempt, receivedAt, place, isReady = true, isStrict = true, save }: TimedStepOptions) {
  const warnings = useSendWarnings(attempt.id);
  const reload = useReloadAttempt(attempt.id);
  const submit = useSubmitAttempt(attempt.id, async () => {
    await save();
    await warnings.flush();
  });

  const reading = { serverNow: attempt.server_now, deadlineAt: attempt.deadline_at, receivedAt };
  const seconds = useSecondsLeft(reading);
  const isTimeUp = seconds === 0;
  const offsetMs = clockOffset(reading);
  const checks = { place, offsetMs, onWarning: warnings.add.bind(warnings) };
  const { latest, finishAbsence } = useScreenChecks({ ...checks, isStrict });
  const camera = useCameraChecks({ ...checks, isEnabled: attempt.monitoring === 'screen_camera' });

  // Not at the end: then there is nothing left to hide, and the person has to see what happens.
  const isRunning = isReady && !isTimeUp && !submit.isPending;
  const lock = useScreenLock({ isOn: isRunning && isStrict, isAsking: camera.state === 'starting' });

  const handIn = () => submit.mutate(undefined, { onError: () => void reload() });
  const {
    count: leaves,
    isOverLimit,
    warning,
  } = useLeaveLimit({
    id: attempt.id,
    isOn: isRunning && isStrict,
    isAsking: camera.state === 'starting',
    onLimit: () => {
      finishAbsence();
      handIn();
    },
  });
  const hasWarning = warning.isOpen && isRunning;

  // The server closes the step by itself. This saves the last words and shows the next screen.
  const endByTime = useEffectEvent(handIn);
  useEffect(() => {
    if (isTimeUp) endByTime();
  }, [isTimeUp]);

  return {
    seconds,
    isTimeUp,
    offsetMs,
    leaves,
    /** What was noted last. */
    latest,
    camera,
    isSubmitting: submit.isPending,
    /** Nothing can be changed any more. */
    isLocked: isTimeUp || submit.isPending,
    /** Close every dialog: they would lie over the cover. */
    isCovered: !!lock || hasWarning || isOverLimit,
    /** For `ScreenCover`. */
    cover: {
      reason: lock,
      warning: { ...warning, isOpen: hasWarning },
      handIn: isOverLimit ? { isFailed: submit.isError, onRetry: handIn } : null,
    },
    reload,
    finish: (onSettled?: () => void) =>
      submit.mutate(undefined, {
        onError: (error) => {
          notify.danger(errorText(error));
          // The step may have ended on the server in the meantime.
          void reload();
        },
        onSettled,
      }),
  };
}
