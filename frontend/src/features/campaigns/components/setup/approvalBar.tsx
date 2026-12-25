'use client';

import { CircleCheckIcon } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useToggleApproval } from '../../api/hooks/useToggleApproval';
import { errorText } from '../../display';
import type { Approval, ApprovalPart } from '../../types';
import { useNeverSaved } from './unsavedChanges';

type ApprovalBarProps = {
  campaignId: string;
  part: ApprovalPart;
  /** Missing for the rules of the whole campaign. */
  jobId?: string;
  approval: Approval | null | undefined;
  updatedAt: string;
  /** Only what is saved can be approved. */
  isDirty: boolean;
  isLocked?: boolean;
  /** Why it cannot be approved yet. */
  blockedReason?: string;
  /** AI wrote it, so a person reads it and approves. Otherwise saving does both, and there is no button. */
  needsReview: boolean;
  /** Such as "Save skills". */
  saveLabel: string;
};

const PART_LABELS: Record<ApprovalPart, string> = { skills: 'skills', steps: 'steps', rules: 'rules' };
/** As in the headings of the screen. */
const SAVE_NAMES: Record<ApprovalPart, string> = { skills: 'skills', steps: 'hiring steps', rules: 'who can apply' };

/** A person checks and approves each part before the campaign can be published. */
export function ApprovalBar({
  campaignId,
  part,
  jobId,
  approval,
  updatedAt,
  isDirty,
  isLocked,
  blockedReason,
  needsReview,
  saveLabel,
}: ApprovalBarProps) {
  const change = useToggleApproval(campaignId, part, updatedAt, jobId);
  // While something is typed, the form itself says what to save.
  useNeverSaved(!approval && !needsReview && !isLocked && !isDirty, SAVE_NAMES[part]);
  const toggle = () => change.mutate(!!approval, { onError: (error) => notify.danger(errorText(error)) });

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
      <p role="status" className="flex items-center gap-2">
        {approval && !isDirty && <CircleCheckIcon aria-hidden className="size-5 text-success-foreground" />}
        {isDirty
          ? `You have changes that are not saved. Press "${saveLabel}".`
          : approval
            ? `${needsReview ? 'Approved' : 'Saved and ready. Confirmed'} by ${approval.approved_by.name}`
            : blockedReason ||
              (needsReview
                ? 'Not approved yet. AI wrote this: read it, then approve. It is needed to publish.'
                : `Not ready yet. Press "${saveLabel}" to confirm it. It is needed to publish.`)}
      </p>
      {needsReview && !isLocked && (
        <Button
          type="button"
          variant={approval ? 'ghost' : 'default'}
          className="max-sm:w-full"
          disabled={change.isPending || (!approval && (isDirty || !!blockedReason))}
          onClick={toggle}
        >
          {approval ? 'Reopen' : isDirty ? 'Save before you approve' : `Approve ${PART_LABELS[part]}`}
        </Button>
      )}
    </div>
  );
}
