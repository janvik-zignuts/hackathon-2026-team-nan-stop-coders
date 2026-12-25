'use client';

import { UnplugIcon } from 'lucide-react';

import { Logo } from '@/components/logo';
import { Button } from '@/components/ui/button';

import { MessageScreen } from '../components/messageScreen';
import { formatDuration } from '../format';
import { useClock } from '../useClock';

/** The interviewers wait this long for a candidate who is gone. */
const WAIT_S = 180;

type RoomProblemProps = {
  /** A sentence from the interviewers about what went wrong. */
  text: string | null;
  isReplaced: boolean;
  /** When the connection was lost, by the clock of this page. */
  lostAt: number | null;
  isRejoining: boolean;
  rejoinError: string | null;
  onRejoin: () => void;
};

/** The whole page, when the call cannot go on without the candidate. */
export function RoomProblem({ text, isReplaced, lostAt, isRejoining, rejoinError, onRejoin }: RoomProblemProps) {
  const [title, detail] = text
    ? ['There is a problem with your interview', text]
    : isReplaced
      ? ['The interview is open in another tab', 'Go on in the other tab, or take the interview back to this one.']
      : ['The call was interrupted', 'Your answers so far are kept. Check your connection and join again.'];
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b px-5 py-4 sm:px-8">
        <Logo />
      </header>
      <main className="flex flex-1 flex-col px-5 py-8 sm:px-8">
        <MessageScreen role="alert" icon={<UnplugIcon />} title={title} text={detail}>
          {!text && !isReplaced && lostAt !== null && <TimeToReturn lostAt={lostAt} />}
          {rejoinError && !isRejoining && <p className="font-bold text-danger-foreground">{rejoinError}</p>}
          <Button type="button" size="lg" disabled={isRejoining} aria-busy={isRejoining} onClick={onRejoin}>
            {isRejoining ? 'Joining…' : isReplaced ? 'Use this tab' : 'Join again'}
          </Button>
        </MessageScreen>
      </main>
    </div>
  );
}

function TimeToReturn({ lostAt }: { lostAt: number }) {
  const leftS = WAIT_S - (useClock() - lostAt) / 1000;
  return (
    // Inside an alert, which would read out every second.
    <div aria-live="off">
      {leftS > 0 ? (
        <p>
          Your interviewers wait for you for{' '}
          <strong role="timer" className="tabular-nums">
            {formatDuration(leftS)}
          </strong>
          . After that, the hiring team has to let you continue.
        </p>
      ) : (
        <p>You were away for more than 3 minutes. The hiring team may have to let you continue.</p>
      )}
    </div>
  );
}
