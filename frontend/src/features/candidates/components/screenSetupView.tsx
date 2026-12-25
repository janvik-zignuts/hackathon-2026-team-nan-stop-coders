'use client';

import { CopyIcon } from 'lucide-react';
import Link from 'next/link';
import { useId, useState } from 'react';

import { Illustration } from '@/components/illustration';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { SelectBox } from '@/components/selectBox';
import { SplitLayout } from '@/components/splitLayout';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import type { CandidateStatus } from '@/lib/candidateStatus';

import { getFirstName } from '../display';
import type { ScreenSetup, Station } from '../types';

type ScreenSetupViewProps = {
  candidate: { id: string; name: string; job: string; status: CandidateStatus };
  setup: ScreenSetup;
  /** What happened last, such as "Code copied." */
  copyMessage: string;
  onCopyCode: () => void;
  onCheck: () => void;
  isChecking: boolean;
  onTestSound: (station: Station) => void;
  /** Omit when the user may not start interviews. */
  onStart?: () => void;
  isStarting: boolean;
};

const getStationName = ({ number, position }: Station) => `Computer ${number}, ${position}`;

export function ScreenSetupView({
  candidate,
  setup,
  copyMessage,
  onCopyCode,
  onCheck,
  isChecking,
  onTestSound,
  onStart,
  isStarting,
}: ScreenSetupViewProps) {
  const id = useId();
  const [listener, setListener] = useState('1');
  const { stations } = setup;
  const firstName = getFirstName(candidate.name);
  const missing = stations.find(({ isReady }) => !isReady);
  const readyCount = stations.filter(({ isReady }) => isReady).length;
  const canStart = candidate.status === 'added' || candidate.status === 'invited';

  let startNote = `Uses 1 credit. You have ${setup.creditsLeft} left.`;
  if (candidate.status === 'in_progress') startNote = 'Started. All three computers are live.';
  else if (!canStart) startNote = `${firstName} has already finished the interview.`;
  else if (missing) startNote = `Connect computer ${missing.number} first.`;

  return (
    <>
      <PageHeader
        title="Set up three computers"
        description={`For ${candidate.name}, ${candidate.job}. One interviewer on each computer.`}
        actions={
          <Button variant="outline" nativeButton={false} render={<Link href={`/candidates/${candidate.id}`} />}>
            Use one screen instead
          </Button>
        }
      />
      <SplitLayout>
        <Panel tone="mint">
          <h2>1. Place the computers in a curve</h2>
          <p>{firstName} sits in the middle and turns to whoever is speaking.</p>
          <Illustration name="three-computers" size={520} className="mx-auto w-full" />
        </Panel>
        <Panel tone="sun">
          <h2>2. Connect each one</h2>
          <p>
            On each computer, open <strong className="wrap-anywhere">{setup.address}</strong> and type this code.
          </p>
          <p className="text-[2.5rem] leading-[1.05] font-extrabold tracking-[0.06em] tabular-nums">
            <span aria-hidden>{setup.code}</span>
            <span className="sr-only">Code {setup.code.replace(/\s/g, '').split('').join(' ')}</span>
          </p>
          <p>Works for the next {setup.codeMinutes} minutes.</p>
          <Button type="button" variant="outline" className="self-start" onClick={onCopyCode}>
            <CopyIcon aria-hidden />
            Copy code
          </Button>
          <p role="status" className="empty:hidden">
            {copyMessage}
          </p>
        </Panel>
      </SplitLayout>
      <SplitLayout>
        <section aria-labelledby={`${id}-check`} className="flex min-w-0 flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id={`${id}-check`}>3. Check each computer</h2>
            <Badge role="status" variant={missing ? 'warning' : 'success'}>
              {missing ? `${readyCount} of ${stations.length} ready` : `All ${stations.length} ready`}
            </Badge>
          </div>
          <ul className="flex flex-col gap-3">
            {stations.map((station) => (
              <li key={station.number} className="flex flex-wrap items-center gap-4 rounded-xl border px-5 py-4.5">
                <Illustration name={station.picture} size={64} />
                <div className="min-w-0 flex-[1_1_11.25rem]">
                  <p className="text-lg font-bold">{station.interviewer}</p>
                  <p className="text-muted-foreground">{getStationName(station)}</p>
                  <p>{station.detail}</p>
                </div>
                <Badge variant={station.isReady ? 'success' : 'warning'}>
                  {station.isReady ? 'Ready' : 'Not connected'}
                </Badge>
                {station.isReady ? (
                  <Button type="button" variant="ghost" className="px-3" onClick={() => onTestSound(station)}>
                    Test sound<span className="sr-only"> on {getStationName(station)}</span>
                  </Button>
                ) : (
                  <Button
                    type="button"
                    variant="outline"
                    disabled={isChecking}
                    aria-busy={isChecking}
                    onClick={onCheck}
                  >
                    Check again<span className="sr-only"> on {getStationName(station)}</span>
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </section>
        <aside aria-label="Start" className="flex min-w-0 flex-col gap-4">
          <Panel>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`${id}-listener`}>Which computer listens to {firstName}?</Label>
              <SelectBox
                id={`${id}-listener`}
                value={listener}
                onValueChange={setListener}
                options={stations.map(({ number, interviewer }) => ({
                  value: String(number),
                  label: `Computer ${number}, ${interviewer}`,
                }))}
                aria-describedby={`${id}-help`}
              />
              <p id={`${id}-help`} className="text-sm text-muted-foreground">
                Only one microphone is on, so there is no echo.
              </p>
            </div>
          </Panel>
          <div className="flex flex-col gap-2">
            {onStart && (
              <Button
                type="button"
                className="w-full"
                disabled={!!missing || !canStart || isStarting}
                aria-busy={isStarting}
                onClick={onStart}
              >
                Start the interview
              </Button>
            )}
            <p role="status" className="text-muted-foreground">
              {startNote}
            </p>
          </div>
        </aside>
      </SplitLayout>
    </>
  );
}
