'use client';

import {
  BriefcaseBusinessIcon,
  CirclePauseIcon,
  CirclePlayIcon,
  CopyPlusIcon,
  PencilIcon,
  PlusIcon,
  Trash2Icon,
} from 'lucide-react';
import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Modal } from '@/components/modal';
import { RowMenu, RowMenuItem } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useUpdateCampaign } from '../../api/hooks/useUpdateCampaign';
import { count, describeExperience, EMPLOYMENT_LABELS, getErrorText, getTitle, POSITION_STATUS } from '../../display';
import { getMissing, readMissing } from '../../missing';
import { getPositionChanges, hasPositionDetails, MIN_DESCRIPTION, type PositionFormOutput } from '../../schema';
import type { EditableCampaign, Position, PositionInput, SavedPosition } from '../../types';
import { PositionForm } from './positionForm';
import { useCopyPosition } from './positionParts';
import { SavedPositionPicker } from './savedPositionPicker';
import { MissingList, ProblemNotice } from './setupParts';

const MAX_POSITIONS = 20;

type Dialog = { type: 'new' } | { type: 'saved' } | { type: 'edit' | 'remove'; position: Position };

// For positions that do not change, only the ID and the status are sent, so their details stay as they are. The
// status is always sent: without it the API takes a position as one that takes new people.
const keep = ({ job_id, status }: Position): PositionInput => ({ job_id, status });

/** The positions of the campaign. Every change is saved at once, because the API replaces the whole list. */
export function PositionsPanel({ campaign }: { campaign: EditableCampaign }) {
  const update = useUpdateCampaign(campaign.id);
  const { copy, isCopying } = useCopyPosition(campaign.id);
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const { jobs: positions, status } = campaign;
  const isDraft = status === 'draft';
  // A published campaign only takes a position that is complete, so a new one waits until it is prepared.
  const newStatus = isDraft ? 'active' : 'inactive';

  const saveList = (jobs: PositionInput[]) => update.mutateAsync({ jobs });
  const close = () => setDialog(null);
  const open = (next: Dialog) => {
    update.reset(); // an old problem must not stay beside a new action
    setDialog(next);
  };
  const done = (message: string) => {
    notify.success(message);
    close();
  };

  const add = async (values: PositionFormOutput) => {
    await saveList([...positions.map(keep), { ...values, status: newStatus }]);
    done('Position added.');
  };
  const addSaved = async ({ id }: SavedPosition) => {
    await saveList([...positions.map(keep), { job_id: id, status: newStatus }]);
    done('Position added.');
  };
  const edit = async (position: Position, values: PositionFormOutput) => {
    await saveList(
      positions.map((item) =>
        item.job_id === position.job_id
          ? { ...keep(item), ...getPositionChanges(item, values), openings: values.openings }
          : keep(item),
      ),
    );
    done('Position saved.');
  };
  const remove = ({ job_id }: Position) =>
    update.mutate(
      { jobs: positions.filter((item) => item.job_id !== job_id).map(keep) },
      { onSuccess: () => notify.success('Position removed.'), onSettled: close },
    );
  const toggle = ({ job_id, status: current }: Position) => {
    const next = current === 'active' ? 'inactive' : 'active';
    update.mutate(
      { jobs: positions.map((item) => (item.job_id === job_id ? { ...keep(item), status: next } : keep(item))) },
      {
        onSuccess: () =>
          notify.success(
            next === 'active' ? 'People can choose this position.' : 'Nobody new can choose this position.',
          ),
      },
    );
  };

  // A pop-up with a form shows its own errors.
  const error = dialog && dialog.type !== 'remove' ? null : update.error;
  const missing = getMissing(error).map((item) => readMissing(item, positions));
  const canAdd = positions.length < MAX_POSITIONS;

  const addButtons = (
    <>
      <Button type="button" onClick={() => open({ type: 'new' })}>
        <PlusIcon aria-hidden />
        Add a position
      </Button>
      <Button type="button" variant="outline" onClick={() => open({ type: 'saved' })}>
        Choose an existing one
      </Button>
    </>
  );

  return (
    <section
      aria-labelledby="campaign-positions"
      aria-busy={update.isPending || isCopying}
      className="flex flex-col gap-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 basis-64">
          <h3 id="campaign-positions">Positions</h3>
          <p className="text-muted-foreground">
            People open one link and choose one position. Each has its own skills, rounds and questions.
          </p>
        </div>
        {positions.length > 0 && canAdd && <div className="flex flex-wrap gap-3">{addButtons}</div>}
      </div>

      {error &&
        (missing.length ? (
          <div role="alert" className="flex flex-col gap-3 rounded-lg bg-warning p-4 text-warning-foreground">
            <p className="font-bold">Finish these first:</p>
            <MissingList items={missing} />
          </div>
        ) : (
          <ProblemNotice>{getErrorText(error)}</ProblemNotice>
        ))}

      {positions.length ? (
        <ul className="flex flex-col gap-3">
          {positions.map((position) => {
            const { label, badge } = POSITION_STATUS[position.status];
            const facts = [
              count(position.openings, 'opening'),
              position.department,
              position.employment_type && EMPLOYMENT_LABELS[position.employment_type],
              describeExperience(position.experience_min, position.experience_max),
            ].filter(Boolean);
            return (
              <li key={position.job_id} className="flex items-start justify-between gap-3 rounded-lg border p-4">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <strong className="wrap-anywhere">{getTitle(position)}</strong>
                    <Badge variant={badge}>{label}</Badge>
                  </div>
                  <p className="wrap-anywhere text-muted-foreground">{facts.join(' · ')}</p>
                  {!hasPositionDetails(position) && (
                    <p className="text-warning-foreground">
                      Still needs a title and a job description of {MIN_DESCRIPTION} characters or more.
                    </p>
                  )}
                </div>
                <RowMenu label={`Actions for ${getTitle(position)}`}>
                  <RowMenuItem icon={<PencilIcon />} onClick={() => open({ type: 'edit', position })}>
                    Edit
                  </RowMenuItem>
                  {canAdd && (
                    <RowMenuItem icon={<CopyPlusIcon />} onClick={() => copy(position.job_id)}>
                      Duplicate position
                    </RowMenuItem>
                  )}
                  <RowMenuItem
                    icon={position.status === 'active' ? <CirclePauseIcon /> : <CirclePlayIcon />}
                    onClick={() => toggle(position)}
                  >
                    {position.status === 'active' ? 'Stop taking new people' : 'Take new people'}
                  </RowMenuItem>
                  <RowMenuItem icon={<Trash2Icon />} isDanger onClick={() => open({ type: 'remove', position })}>
                    Remove
                  </RowMenuItem>
                </RowMenu>
              </li>
            );
          })}
        </ul>
      ) : (
        <div className="flex flex-col items-center gap-4 rounded-xl border border-dashed px-6 py-8 text-center">
          <BriefcaseBusinessIcon aria-hidden className="size-8 text-primary" />
          <p>Who do you want to hire? Add at least one position.</p>
          <div className="flex flex-wrap justify-center gap-3">{addButtons}</div>
        </div>
      )}
      {!canAdd && <p className="text-muted-foreground">A campaign can have {MAX_POSITIONS} positions at most.</p>}

      <Modal
        open={dialog?.type === 'new' || dialog?.type === 'edit'}
        onOpenChange={(isOpen) => !isOpen && close()}
        size="lg"
        title={dialog?.type === 'edit' ? `Edit ${getTitle(dialog.position)}` : 'Add a new position'}
        description={
          isDraft || dialog?.type === 'edit' ? undefined : 'It stays closed for new people until you have prepared it.'
        }
      >
        <PositionForm
          position={dialog?.type === 'edit' ? dialog.position : null}
          onSubmit={(values) => (dialog?.type === 'edit' ? edit(dialog.position, values) : add(values))}
        />
      </Modal>
      <Modal
        open={dialog?.type === 'saved'}
        onOpenChange={(isOpen) => !isOpen && close()}
        size="lg"
        title="Choose an existing position"
        description="These are the positions of your organisation."
      >
        <SavedPositionPicker usedIds={positions.map(({ job_id }) => job_id)} onAdd={addSaved} />
      </Modal>
      <ConfirmDialog
        open={dialog?.type === 'remove'}
        onOpenChange={(isOpen) => !isOpen && close()}
        title={dialog?.type === 'remove' ? `Remove ${getTitle(dialog.position)}?` : ''}
        description="Its skills, rounds and questions in this campaign are removed too. This cannot be undone."
        confirmLabel="Remove position"
        isConfirming={update.isPending}
        onConfirm={() => dialog?.type === 'remove' && remove(dialog.position)}
      />
    </section>
  );
}
