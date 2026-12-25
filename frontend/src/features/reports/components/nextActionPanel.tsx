'use client';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';

import type { OpenDialog } from '../dialog';
import { getFirstName } from '../labels';
import { canOfferTime, getOutcomes } from '../rules';
import type { ReportTab } from '../searchParams';
import type { Report } from '../types';

type NextActionPanelProps = {
  report: Report;
  onOpenDialog: OpenDialog;
  onOpenTab: (tab: ReportTab) => void;
};

type Action = { label: string; run: () => void };

/** What has to happen now, with its button. It stays above the tabs, so a decision is always one click away. */
export function NextActionPanel({ report, onOpenDialog, onOpenTab }: NextActionPanelProps) {
  const { code, text, who } = report.next_action;
  const canDecide = getOutcomes(report).length > 0;
  const decide: Action | null = canDecide
    ? { label: 'Make a decision', run: () => onOpenDialog({ kind: 'decide' }) }
    : null;
  // Someone added without a campaign has only the interview, so its time is the first thing to do.
  const offerInterview: Action | null =
    report.type === 'NORMAL' &&
    report.stage === 'applied' &&
    report.allowed.next_step?.kind === 'interview' &&
    getOutcomes(report).includes('move_forward')
      ? {
          label: 'Offer an interview time',
          run: () => onOpenDialog({ kind: 'decide', outcome: 'move_forward' }),
        }
      : null;
  const main =
    getMainAction(report, onOpenDialog, onOpenTab) ?? offerInterview ?? (isDecisionTime(code) ? decide : null);

  const owner = { team: 'Your turn', candidate: `Waiting for ${getFirstName(report.name)}`, nobody: 'Nothing to do' };
  return (
    <Panel
      tone={who === 'team' ? 'sun' : 'mint'}
      aria-labelledby="next-title"
      className="flex-row flex-wrap items-center justify-between"
    >
      <div className="min-w-0 flex-[1_1_16rem]">
        <p>{owner[who]}</p>
        <h2 id="next-title" className="wrap-break-word">
          {text}
        </h2>
        {who === 'team' && !main && !decide && <p>Someone in your team who may do this has to act.</p>}
      </div>
      <div className="flex flex-wrap gap-3">
        {main && (
          <Button type="button" onClick={main.run}>
            {main.label}
          </Button>
        )}
        {decide && main !== decide && (
          <Button type="button" variant="outline" onClick={decide.run}>
            {decide.label}
          </Button>
        )}
      </div>
    </Panel>
  );
}

const isDecisionTime = (code: Report['next_action']['code']) =>
  code === 'review_application' || code === 'next_step' || code === 'final_decision';

/** Only what this person may do. The API gives the code without looking at every permission. */
function getMainAction(report: Report, onOpenDialog: OpenDialog, onOpenTab: (tab: ReportTab) => void): Action | null {
  const { allowed, requests } = report;
  switch (report.next_action.code) {
    case 'answer_request': {
      const request = requests.find(({ kind, is_open }) => kind === 'help_request' && is_open);
      if (!request?.id || !allowed.can_update) return null;
      const { id } = request;
      return { label: 'Reply', run: () => onOpenDialog({ kind: 'help', request: { ...request, id } }) };
    }
    case 'session_stopped': {
      const attemptId = requests.find(({ kind }) => kind === 'session_stopped')?.id;
      if (!attemptId || !allowed.can_update) return null;
      return { label: 'Let them continue', run: () => onOpenDialog({ kind: 'continue', attemptId }) };
    }
    case 'new_time_requested':
    case 'missed_time':
    case 'set_interview_time':
      return canOfferTime(report)
        ? { label: report.window ? 'Offer a new time' : 'Set a time', run: () => onOpenDialog({ kind: 'time' }) }
        : null;
    case 'add_ratings':
      return allowed.can_rate ? { label: 'Rate the skills', run: () => onOpenTab('team') } : null;
    case 'check_warnings':
      return { label: 'Check the warnings', run: () => onOpenTab('checks') };
    case 'mark_answers':
      return allowed.can_change_marks ? { label: 'Open the answers', run: () => onOpenTab('answers') } : null;
    default:
      return null;
  }
}
