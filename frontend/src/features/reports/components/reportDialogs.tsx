'use client';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Modal } from '@/components/modal';
import { notify } from '@/lib/notify';

import { useAcceptAnyway } from '../api/hooks/useAcceptAnyway';
import { useContinueAttempt } from '../api/hooks/useContinueAttempt';
import { useCountAgain } from '../api/hooks/useCountAgain';
import { useEndAttempt } from '../api/hooks/useEndAttempt';
import { useLeaveOut } from '../api/hooks/useLeaveOut';
import type { ReportDialog } from '../dialog';
import { HELP_TITLES, STEP_NAMES } from '../labels';
import type { Report } from '../types';
import { DecisionForm } from './decisionForm';
import { HelpReplyForm } from './helpReplyForm';
import { OfferTimeForm } from './offerTimeForm';
import { ReasonForm } from './reasonForm';
import { SecondTryForm } from './secondTryForm';

type ReportDialogsProps = { report: Report; dialog: ReportDialog | null; onClose: () => void };

/** Every pop-up of a report. The one who opens it checks first that the action is allowed. */
export function ReportDialogs({ report, dialog, onClose }: ReportDialogsProps) {
  const { id, name } = report;
  const acceptAnyway = useAcceptAnyway(id);
  const leaveOut = useLeaveOut(id);
  const countAgain = useCountAgain(id);
  const continueAttempt = useContinueAttempt(id);
  const endAttempt = useEndAttempt(id);

  const closeOn = (open: boolean) => !open && onClose();
  const done = (message: string) => () => {
    notify.success(message);
    onClose();
  };
  /** Closed after an error too: the page then shows the latest, and the action may no longer fit. */
  const finish = (message: string) => ({
    onSuccess: done(message),
    onError: (error: Error) => {
      notify.danger(error.message);
      onClose();
    },
  });

  const helpType = dialog?.kind === 'help' ? dialog.request.help_type : null;
  const stepName = dialog && 'step' in dialog ? STEP_NAMES[dialog.step.kind].toLowerCase() : 'step';

  return (
    <>
      <Modal
        open={dialog?.kind === 'decide'}
        onOpenChange={closeOn}
        title="Your decision"
        description={`${name}, ${report.job.title}`}
        size="lg"
      >
        {dialog?.kind === 'decide' && <DecisionForm report={report} initialOutcome={dialog.outcome} onDone={onClose} />}
      </Modal>

      <Modal
        open={dialog?.kind === 'time'}
        onOpenChange={closeOn}
        title={report.window ? 'Change the interview time' : 'Set an interview time'}
        description={`When ${name} can join the interview.`}
        size="lg"
      >
        {dialog?.kind === 'time' && <OfferTimeForm report={report} onDone={onClose} />}
      </Modal>

      <Modal
        open={dialog?.kind === 'help'}
        onOpenChange={closeOn}
        title="Reply to the request"
        description={helpType ? `${name}: ${HELP_TITLES[helpType].toLowerCase()}.` : undefined}
        size="lg"
      >
        {dialog?.kind === 'help' && <HelpReplyForm applicationId={id} request={dialog.request} onDone={onClose} />}
      </Modal>

      <Modal
        open={dialog?.kind === 'secondTry'}
        onOpenChange={closeOn}
        title="Offer a second try"
        description={`${name} can take the ${stepName} again.`}
        size="lg"
      >
        {dialog?.kind === 'secondTry' && <SecondTryForm report={report} step={dialog.step} onDone={onClose} />}
      </Modal>

      <Modal
        open={dialog?.kind === 'accept'}
        onOpenChange={closeOn}
        title="Accept anyway"
        description="They do not fit every rule of the campaign. Say why you want to go on with them."
      >
        <ReasonForm
          submitLabel="Accept anyway"
          pendingLabel="Saving…"
          onSubmit={acceptAnyway.mutateAsync}
          onDone={done('Accepted. Your reason is saved.')}
        />
      </Modal>

      <Modal
        open={dialog?.kind === 'leaveOut'}
        onOpenChange={closeOn}
        title={`Leave out the ${stepName}`}
        description="It no longer counts for this candidate. The other step then makes up the whole score."
      >
        {dialog?.kind === 'leaveOut' && (
          <ReasonForm
            submitLabel="Leave out"
            pendingLabel="Saving…"
            onSubmit={(reason) => leaveOut.mutateAsync({ step_id: dialog.step.step_id, reason })}
            onDone={done('This step no longer counts.')}
          />
        )}
      </Modal>

      <ConfirmDialog
        open={dialog?.kind === 'countAgain'}
        onOpenChange={closeOn}
        title={`Count the ${stepName} again?`}
        description="It becomes part of the score again, and the candidate has to finish it."
        confirmLabel="Count it again"
        confirmVariant="default"
        isConfirming={countAgain.isPending}
        onConfirm={() =>
          dialog?.kind === 'countAgain' && countAgain.mutate(dialog.step.step_id, finish('This step counts again.'))
        }
      />

      <ConfirmDialog
        open={dialog?.kind === 'continue'}
        onOpenChange={closeOn}
        title="Let them continue?"
        description={`${name} gets an email with a new link and has 24 hours to come back. They go on at the same question, and the clock starts again then.`}
        confirmLabel="Let them continue"
        confirmVariant="default"
        isConfirming={continueAttempt.isPending}
        onConfirm={() =>
          dialog?.kind === 'continue' &&
          continueAttempt.mutate(dialog.attemptId, finish('They can continue. The email is on its way.'))
        }
      />

      <ConfirmDialog
        open={dialog?.kind === 'end'}
        onOpenChange={closeOn}
        title="End this session?"
        description="The answers given so far count. This cannot be undone, but you can offer a second try later."
        confirmLabel="End the session"
        isConfirming={endAttempt.isPending}
        onConfirm={() =>
          dialog?.kind === 'end' &&
          endAttempt.mutate(dialog.attemptId, finish('Session ended. The answers given count.'))
        }
      />
    </>
  );
}
