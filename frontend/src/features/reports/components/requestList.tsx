import { LineList } from '@/components/lineList';
import { Panel } from '@/components/panel';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatRecent } from '@/lib/formatDate';

import type { OpenDialog } from '../dialog';
import { HELP_STATUSES, HELP_TITLES, STEP_NAMES } from '../labels';
import { canChange, canOfferSecondTry, canOfferTime } from '../rules';
import type { Report, TeamRequest } from '../types';

function getTitle({ kind, help_type, step_kind }: TeamRequest): string {
  switch (kind) {
    case 'help_request':
      return HELP_TITLES[help_type ?? 'other'];
    case 'session_stopped':
      return `${step_kind ? STEP_NAMES[step_kind] : 'Session'} stopped, because the connection was lost`;
    case 'new_time_requested':
      return 'Asked for another interview time';
    case 'missed_time':
      return 'Missed the interview time';
    case 'deletion_request':
      return 'Asked to delete their personal data';
  }
}

/** What the candidate asked for or what went wrong. Interviewers get none of it. */
export function RequestList({ report, onOpenDialog }: { report: Report; onOpenDialog: OpenDialog }) {
  if (!report.requests.length) return null;
  return (
    <Panel aria-labelledby="requests-title">
      <h2 id="requests-title">Requests and problems</h2>
      <LineList>
        {report.requests.map((request) => (
          <li key={`${request.kind}-${request.id}`} className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h3>{getTitle(request)}</h3>
              {request.help_status && (
                <Badge variant={HELP_STATUSES[request.help_status].variant}>
                  {HELP_STATUSES[request.help_status].label}
                </Badge>
              )}
              <span className="text-muted-foreground">{formatRecent(request.created_at)}</span>
            </div>
            {request.note && <blockquote className="wrap-anywhere">“{request.note}”</blockquote>}
            {request.reply && (
              <p className="wrap-anywhere">
                <strong>Your team: </strong>
                {request.reply}
              </p>
            )}
            {request.kind === 'deletion_request' &&
              (report.allowed.can_complete_deletion ? (
                <TextLink href="/messages?tab=requests" className="self-start">
                  Open data requests
                </TextLink>
              ) : (
                <p>Only the owner of your organisation can delete the data of a candidate.</p>
              ))}
            <RequestActions report={report} request={request} onOpenDialog={onOpenDialog} />
          </li>
        ))}
      </LineList>
    </Panel>
  );
}

type RequestActionsProps = { report: Report; request: TeamRequest; onOpenDialog: OpenDialog };

function RequestActions({ report, request, onOpenDialog }: RequestActionsProps) {
  const { id, kind } = request;
  if (!request.is_open) return null;

  if (kind === 'help_request' && id && report.allowed.can_update) {
    return (
      <Button
        type="button"
        variant="outline"
        className="self-start"
        onClick={() => onOpenDialog({ kind: 'help', request: { ...request, id } })}
      >
        {request.help_status === 'talking' ? 'Approve or arrange' : 'Reply'}
      </Button>
    );
  }
  if ((kind === 'new_time_requested' || kind === 'missed_time') && canOfferTime(report)) {
    return (
      <Button type="button" variant="outline" className="self-start" onClick={() => onOpenDialog({ kind: 'time' })}>
        Offer a new time
      </Button>
    );
  }
  if (kind === 'session_stopped' && id && canChange(report)) {
    const stepId = report.attempts.find((attempt) => attempt.id === id)?.step_id;
    const step = report.steps.find(({ step_id }) => step_id === stepId);
    return (
      <div className="flex flex-wrap gap-3">
        <Button type="button" variant="outline" onClick={() => onOpenDialog({ kind: 'continue', attemptId: id })}>
          Let them continue
        </Button>
        {step && canOfferSecondTry(report, step) && (
          <Button type="button" variant="outline" onClick={() => onOpenDialog({ kind: 'secondTry', step })}>
            Offer a second try
          </Button>
        )}
        <Button
          type="button"
          variant="outline-destructive"
          onClick={() => onOpenDialog({ kind: 'end', attemptId: id })}
        >
          End the session
        </Button>
      </div>
    );
  }
  return null;
}
