'use client';

import { useState } from 'react';

import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useAcceptAnyway } from '../../api/hooks/useAcceptAnyway';
import type { ApplicationDetail } from '../../types';
import { ReasonForm } from './reasonForm';

export function RulePanel({ application }: { application: ApplicationDetail }) {
  const { rule, allowed } = application;
  const accept = useAcceptAnyway(application.id);
  const [isAccepting, setIsAccepting] = useState(false);
  const canAccept = allowed.can_update && rule.result !== 'met' && !rule.override_reason;

  return (
    <Panel aria-labelledby="rule-title">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="rule-title">Who can apply</h2>
        <Badge variant={rule.result === 'met' ? 'success' : 'warning'}>
          {rule.result === 'met' ? 'Fits' : rule.override_reason ? 'Accepted anyway' : 'Check'}
        </Badge>
      </div>
      {rule.result === 'met' && <p>This person fits every rule.</p>}
      {rule.reasons.map((reason) => (
        <p key={reason.expected} className="wrap-break-word">
          {reason.expected}. Their answer: {reason.actual || 'not given'}.
        </p>
      ))}
      {rule.override_reason && (
        <p className="wrap-break-word">
          Accepted anyway{rule.override_by && ` by ${rule.override_by}`}: {rule.override_reason}
        </p>
      )}
      {canAccept &&
        (isAccepting ? (
          <ReasonForm
            submitLabel="Accept anyway"
            onSubmit={async (reason) => {
              await accept.mutateAsync(reason);
              notify.success('Accepted.');
            }}
            onDone={() => setIsAccepting(false)}
          />
        ) : (
          <Button
            type="button"
            variant="outline"
            className="self-start max-sm:w-full"
            onClick={() => setIsAccepting(true)}
          >
            Accept anyway
          </Button>
        ))}
    </Panel>
  );
}
