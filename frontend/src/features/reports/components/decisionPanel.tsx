'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { getStageDisplay } from '@/lib/candidateStage';
import { formatDateTime } from '@/lib/formatDate';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useDecisions } from '../api/hooks/useDecisions';
import { decidedLabels } from '../display';
import type { Report } from '../types';
import { DecisionForm } from './decisionForm';

export function DecisionPanel({ report }: { report: Report }) {
  const [isOpen, setIsOpen] = useState(false);
  // The API lists decisions only for the hiring team, not for interviewers.
  const canReadDecisions = usePermissions().can('candidates.read');
  const { stage, on_hold: isOnHold, allowed } = report;
  const isFinal = stage === 'selected' || stage === 'rejected';

  return (
    <Panel tone="sun" id="decision" aria-labelledby="decision-title" className="scroll-mt-24 panel:p-7">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex min-w-0 flex-[1_1_17.5rem] flex-col gap-1">
          <div className="flex flex-wrap items-center gap-3">
            <h2 id="decision-title">Your decision</h2>
            {isFinal && <Badge variant="plain">{getStageDisplay(stage).label}</Badge>}
            {!isFinal && isOnHold && <Badge variant="plain">On hold</Badge>}
          </div>
          {!isFinal && <p>Verviq AI does not decide. Read the report, then record what you chose.</p>}
        </div>
        {allowed.can_decide && !isOpen && (
          <Button type="button" className="print:hidden" onClick={() => setIsOpen(true)}>
            {isOnHold ? 'Change decision' : 'Record a decision'}
          </Button>
        )}
      </div>
      {allowed.can_decide && isOpen && <DecisionForm report={report} onDone={() => setIsOpen(false)} />}
      {canReadDecisions && !isOpen && <LatestDecision applicationId={report.id} />}
    </Panel>
  );
}

function LatestDecision({ applicationId }: { applicationId: string }) {
  const { data, error, refetch } = useDecisions(applicationId);
  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={() => void refetch()}
      loadingLabel="Loading the last decision…"
      skeleton={<p>Loading the last decision…</p>}
    >
      {({ items: [latest] }) =>
        latest && (
          <div role="status" className="wrap-break-word">
            <p>
              <strong>Last decision: {decidedLabels[latest.outcome]}.</strong>{' '}
              {[latest.decided_by, formatDateTime(latest.created_at)].filter(Boolean).join(', ')}
            </p>
            {latest.reason && (
              <p>
                <strong>Reason, for your team:</strong> {latest.reason}
              </p>
            )}
          </div>
        )
      }
    </AsyncContent>
  );
}
