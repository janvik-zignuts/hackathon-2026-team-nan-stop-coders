'use client';

import { Panel } from '@/components/panel';
import { KeyValueList } from '@/components/keyValueList';
import { SplitLayout } from '@/components/splitLayout';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDay, formatRecent } from '@/lib/formatDate';
import { usePermissions } from '@/lib/rbac/usePermissions';

import type { OpenDialog } from '../dialog';
import { RULE_NAMES } from '../labels';
import { canChange, canOfferTime } from '../rules';
import type { Report } from '../types';
import { PersonalLinkPanel } from './personalLinkPanel';
import { RecommendationPanel } from './recommendationPanel';
import { RequestList } from './requestList';
import { ResumePanel } from './resumePanel';
import { ResumeQuestionsPanel } from './resumeQuestionsPanel';
import { ScorePanels } from './scorePanels';

export function OverviewTab({ report, onOpenDialog }: { report: Report; onOpenDialog: OpenDialog }) {
  const { can } = usePermissions();
  const isWithdrawn = !!report.withdrawn_at;
  const hasInterview = report.steps.some(({ kind, left_out }) => kind === 'interview' && !left_out);
  return (
    <SplitLayout>
      <div className="flex min-w-0 flex-col gap-6">
        <RequestList report={report} onOpenDialog={onOpenDialog} />
        {!isWithdrawn && <RecommendationPanel report={report} />}
        <ScorePanels report={report} onOpenDialog={onOpenDialog} />
        {!isWithdrawn && report.type === 'CAMPAIGN' && <RulesPanel report={report} onOpenDialog={onOpenDialog} />}
        {!isWithdrawn && <ResumePanel report={report} />}
        {!isWithdrawn && hasInterview && report.stage === 'interview' && can('candidates.update') && (
          <ResumeQuestionsPanel applicationId={report.id} />
        )}
      </div>
      <aside aria-label="About this candidate" className="flex min-w-0 flex-col gap-6">
        {!isWithdrawn && <DetailsPanel report={report} />}
        <InterviewTimePanel report={report} onOpenDialog={onOpenDialog} />
        {report.allowed.can_update && <PersonalLinkPanel applicationId={report.id} name={report.name} />}
      </aside>
    </SplitLayout>
  );
}

const RULE_RESULTS = {
  met: { label: 'Fits', variant: 'success' },
  not_met: { label: 'Does not fit', variant: 'destructive' },
  unknown: { label: 'Not known', variant: 'warning' },
} as const;

function RulesPanel({ report, onOpenDialog }: { report: Report; onOpenDialog: OpenDialog }) {
  const { result, reasons, override_reason, override_by } = report.rule;
  return (
    <Panel aria-labelledby="rules-title">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="rules-title">Who can apply</h2>
        <Badge variant={RULE_RESULTS[result].variant}>{RULE_RESULTS[result].label}</Badge>
      </div>
      {result === 'met' && <p>They fit every rule of the campaign.</p>}
      {reasons.length > 0 && (
        <ul className="flex flex-col gap-3">
          {reasons.map(({ rule, result: ruleResult, expected, actual }) => (
            <li key={rule} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
              <span className="min-w-0 wrap-anywhere">
                <strong>{RULE_NAMES[rule]}: </strong>
                {actual || 'not given'}. Your rule: {expected}.
              </span>
              <Badge variant={RULE_RESULTS[ruleResult].variant}>{RULE_RESULTS[ruleResult].label}</Badge>
            </li>
          ))}
        </ul>
      )}
      {override_reason ? (
        <p className="wrap-anywhere">
          <strong>Accepted anyway{override_by && ` by ${override_by}`}: </strong>
          {override_reason}
        </p>
      ) : (
        result !== 'met' &&
        canChange(report) && (
          <Button
            type="button"
            variant="outline"
            className="self-start"
            onClick={() => onOpenDialog({ kind: 'accept' })}
          >
            Accept anyway
          </Button>
        )
      )}
    </Panel>
  );
}

function DetailsPanel({ report }: { report: Report }) {
  const { support } = report;
  const help = support && [
    support.extra_time && 'extra time',
    support.text_only && 'typing only',
    support.camera_off && 'no camera',
  ];
  const helpText = help?.filter(Boolean).join(', ');
  const items = [
    { label: 'Email', value: report.email },
    { label: 'Phone', value: report.phone },
    { label: 'City', value: report.location },
    { label: 'Course', value: report.degree },
    { label: 'Graduation year', value: report.graduation_year },
    { label: 'Marks', value: report.marks_percent === null ? null : `${report.marks_percent}%` },
    {
      label: 'Experience',
      value: report.experience_years === null ? null : `${report.experience_years} years`,
    },
    { label: report.type === 'NORMAL' ? 'Added on' : 'Applied on', value: formatDay(report.applied_at) },
    { label: 'Approved help', value: helpText },
  ];
  return (
    <Panel aria-labelledby="details-title">
      <h2 id="details-title">Application details</h2>
      <KeyValueList
        className="[&_dd]:wrap-anywhere"
        items={items.filter(({ value }) => value !== null && value !== undefined && value !== '')}
      />
    </Panel>
  );
}

function InterviewTimePanel({ report, onOpenDialog }: { report: Report; onOpenDialog: OpenDialog }) {
  const { window } = report;
  const canOffer = canOfferTime(report);
  if (!window && !canOffer) return null;
  return (
    <Panel aria-labelledby="time-title">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="time-title">Interview time</h2>
        {window?.missed && <Badge variant="warning">Missed</Badge>}
      </div>
      {window ? (
        <KeyValueList
          items={[
            { label: 'From', value: formatRecent(window.starts_at) },
            { label: 'Until', value: formatRecent(window.ends_at) },
          ]}
        />
      ) : (
        <p>No time is set yet. They cannot start before it is.</p>
      )}
      {canOffer && (
        <Button type="button" variant="outline" className="self-start" onClick={() => onOpenDialog({ kind: 'time' })}>
          {window ? 'Change the time' : 'Set a time'}
        </Button>
      )}
    </Panel>
  );
}
