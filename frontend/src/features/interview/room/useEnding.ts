import { useEffect, useEffectEvent, useRef, useState } from 'react';

import { useEndInterview } from '../api/hooks/useEndInterview';

/** Time for the interviewers to say goodbye before the server ends the interview itself. */
const GOODBYE_MS = 12_000;
/** Shorter than the two seconds after which the interviewers close the room. */
const AFTER_END_MS = 1500;

type EndingOptions = {
  /** The interviewers say that it is over. */
  hasEnded: boolean;
  /** Whether the wish reached the room. */
  requestEnd: () => Promise<boolean>;
  onEnded: () => void;
};

/** Ends the interview: with the interviewers first, and without them when they do not react. */
export function useEnding({ hasEnded, requestEnd, onEnded }: EndingOptions) {
  const { mutateAsync } = useEndInterview();
  const [isEnding, setIsEnding] = useState(false);
  const [hasFailed, setHasFailed] = useState(false);
  const isSending = useRef(false);
  const isDone = useRef(false);

  const finish = () => {
    if (isDone.current) return;
    isDone.current = true;
    onEnded();
  };

  const endOnServer = async () => {
    if (isSending.current) return;
    isSending.current = true;
    try {
      await mutateAsync();
      finish();
    } catch {
      // Not ended, so the page must not say so.
      setIsEnding(false);
      setHasFailed(true);
    }
    isSending.current = false;
  };

  const onOver = useEffectEvent(finish);
  useEffect(() => {
    if (!hasEnded) return;
    const timer = setTimeout(() => onOver(), AFTER_END_MS);
    return () => clearTimeout(timer);
  }, [hasEnded]);

  const onNoGoodbye = useEffectEvent(endOnServer);
  useEffect(() => {
    if (!isEnding || hasEnded) return;
    const timer = setTimeout(() => void onNoGoodbye(), GOODBYE_MS);
    return () => clearTimeout(timer);
  }, [isEnding, hasEnded]);

  const leave = async () => {
    if (isEnding) return;
    // After a failure the interviewers already know the wish, or they are not there.
    const wasAsked = hasFailed;
    setHasFailed(false);
    setIsEnding(true);
    if (wasAsked || !(await requestEnd())) await endOnServer();
  };

  return { isEnding, hasFailed, leave: () => void leave(), finish };
}
