'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Modal } from '@/components/modal';
import { Button } from '@/components/ui/button';
import { labelOf } from '@/lib/labelOf';
import { stepLabels } from '@/lib/roundKind';

import { useApplication } from '../api/hooks/useApplication';
import type { ApplicationDetail, DecisionOutcome } from '../types';
import { DECISION_ACTIONS, DecisionForm, outcomesFor } from './decisionPanel';

export type PersonToDecide = { id: string; name: string; outcome: DecisionOutcome | null };

/** A decision outside the profile. `outcome` is null to let the person choose. */
export function DecisionDialog({ person, onClose }: { person: PersonToDecide | null; onClose: () => void }) {
  return (
    <Modal
      open={!!person}
      onOpenChange={(open) => !open && onClose()}
      title={person ? `Decide about ${person.name}` : ''}
    >
      {person && <Decision key={`${person.id}-${person.outcome}`} person={person} onClose={onClose} />}
    </Modal>
  );
}

function Decision({ person, onClose }: { person: PersonToDecide; onClose: () => void }) {
  const application = useApplication(person.id);
  return (
    <AsyncContent
      data={application.data}
      error={application.error}
      onRetry={() => void application.refetch()}
      loadingLabel="Loading this person…"
    >
      {(data) => <Choice key={data.version} application={data} first={person.outcome} onClose={onClose} />}
    </AsyncContent>
  );
}

type ChoiceProps = { application: ApplicationDetail; first: DecisionOutcome | null; onClose: () => void };

function Choice({ application, first, onClose }: ChoiceProps) {
  const outcomes = outcomesFor(application);
  const [outcome, setOutcome] = useState(first && outcomes.includes(first) ? first : null);
  const next = application.allowed.next_step;

  if (!outcomes.length) return <p>There is nothing for you to decide here.</p>;
  return (
    <div className="flex flex-col gap-4">
      <p>{application.next_action.text}</p>
      {outcome ? (
        <>
          <h3>
            {DECISION_ACTIONS[outcome]}
            {outcome === 'move_forward' && next && ` to: ${labelOf(stepLabels, next.kind)}`}
          </h3>
          <DecisionForm key={outcome} application={application} outcome={outcome} onDone={onClose} />
        </>
      ) : (
        <div className="flex flex-wrap gap-3">
          {outcomes.map((item) => (
            <Button key={item} type="button" variant="outline" onClick={() => setOutcome(item)}>
              {DECISION_ACTIONS[item]}
            </Button>
          ))}
        </div>
      )}
    </div>
  );
}
