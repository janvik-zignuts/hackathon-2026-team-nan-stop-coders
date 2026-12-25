import Link from 'next/link';

import { Panel } from '@/components/panel';
import { ScoreRing } from '@/components/scoreRing';
import { Button } from '@/components/ui/button';

import { getFirstName } from '../display';
import type { Candidate } from '../types';

/** Takes the place of the invite once the interview has started. */
export function InterviewStatusPanel({ candidate, canOpenReport }: { candidate: Candidate; canOpenReport: boolean }) {
  const { id, name, score } = candidate;
  const firstName = getFirstName(name);

  if (score === null) {
    return (
      <Panel as="aside" tone="sun" aria-label="Interview">
        <h2>The interview is in progress</h2>
        <p>The report is ready soon after {firstName} finishes.</p>
      </Panel>
    );
  }

  return (
    <Panel as="aside" tone="mint" aria-label="Interview">
      <h2>The interview is scored</h2>
      <ScoreRing
        percent={score}
        value={score}
        caption="of 100"
        label={`Score ${score} of 100`}
        className="self-center"
      />
      {canOpenReport && (
        <Button nativeButton={false} render={<Link href={`/reports/${id}`} />}>
          Open report
        </Button>
      )}
    </Panel>
  );
}
