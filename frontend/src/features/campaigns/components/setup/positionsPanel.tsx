'use client';

import {
  BriefcaseBusinessIcon,
  CirclePauseIcon,
  CirclePlayIcon,
  PlusIcon,
  RefreshCwIcon,
  Trash2Icon,
} from 'lucide-react';
import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Modal } from '@/components/modal';
import { RowMenu, RowMenuItem } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useAddPosition, useSyncPosition } from '../../api/hooks/useAddPosition';
import { useUpdateCampaign } from '../../api/hooks/useUpdateCampaign';
import { count, describeExperience, EMPLOYMENT_LABELS, getErrorText, getTitle, POSITION_STATUS } from '../../display';
import { getMissing, readMissing } from '../../missing';
import { getPositionSetup } from '../../setupSteps';
import type { EditableCampaign, Position, PositionInput, SavedPosition } from '../../types';
import { OpeningDetails } from './openingDetails';
import { EditOpeningLink } from './openingLinks';
import { PositionSetupView } from './positionSetupView';
import { SavedPositionPicker } from './savedPositionPicker';
import { MissingList, ProblemNotice } from './setupParts';

const MAX_POSITIONS = 20;

type Dialog = { type: 'choose' } | { type: 'remove'; position: Position };

// Without a status, the API keeps the one that is saved.
const keep = ({ job_id }: Position): PositionInput => ({ job_id });

/** The positions of the campaign. Every change is saved at once. Their details and setup belong to the opening. */
export function PositionsPanel({ campaign }: { campaign: EditableCampaign }) {
  const update = useUpdateCampaign(campaign.id);
  const addPosition = useAddPosition(campaign.id);
  const sync = useSyncPosition(campaign.id);
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const { jobs: positions } = campaign;

  const close = () => setDialog(null);
  const open = (next: Dialog) => {
    // An old problem must not stay beside a new action.
    update.reset();
    sync.reset();
    setDialog(next);
  };

  const add = async ({ id }: SavedPosition) => {
    await addPosition.mutateAsync(id);
    notify.success('Position added.');
    close();
  };
  const remove = ({ job_id }: Position) =>
    update.mutate(
      { jobs: positions.filter((item) => item.job_id !== job_id).map(keep) },
      { onSuccess: () => notify.success('Position removed.'), onSettled: close },
    );
  const updateFromOpening = ({ job_id }: Position) => {
    update.reset();
    sync.mutate(job_id, { onSuccess: () => notify.success('Updated. The campaign has the newest version.') });
  };
  const toggle = ({ job_id, status: current }: Position) => {
    const next = current === 'active' ? 'inactive' : 'active';
    sync.reset();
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

  // The pop-up to choose an opening shows its own errors.
  const error = dialog?.type === 'choose' ? null : (update.error ?? sync.error);
  const missing = getMissing(error).map((item) => readMissing(item, positions));
  const canAdd = positions.length < MAX_POSITIONS;

  const addButton = (
    <Button type="button" onClick={() => open({ type: 'choose' })}>
      <PlusIcon aria-hidden />
      Choose an opening
    </Button>
  );

  return (
    <section
      aria-labelledby="campaign-positions"
      aria-busy={update.isPending || sync.isPending}
      className="flex flex-col gap-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 basis-64">
          <h3 id="campaign-positions">Positions</h3>
          <p className="text-muted-foreground">
            People open one link and choose one position. Each one is an opening with its own skills, rounds and
            questions.
          </p>
        </div>
        {positions.length > 0 && canAdd && addButton}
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
            const setup = getPositionSetup(campaign, position.job_id);
            const facts = [
              count(position.openings, 'opening'),
              position.department,
              position.employment_type && EMPLOYMENT_LABELS[position.employment_type],
              describeExperience(position.experience_min, position.experience_max),
            ].filter(Boolean);
            return (
              <li key={position.job_id} className="flex items-start justify-between gap-3 rounded-lg border p-4">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <strong className="wrap-anywhere">{getTitle(position)}</strong>
                    <Badge variant={badge}>{label}</Badge>
                  </div>
                  <p className="wrap-anywhere text-muted-foreground">{facts.join(' · ')}</p>
                  {setup?.can_update_from_opening && (
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg bg-sun-soft px-4 py-3 text-sun-foreground">
                      <p className="min-w-0 flex-1 basis-56">
                        The opening has changed since you added it. This campaign still has the older version.
                      </p>
                      <Button
                        type="button"
                        variant="outline"
                        className="text-foreground"
                        disabled={sync.isPending}
                        onClick={() => updateFromOpening(position)}
                      >
                        <RefreshCwIcon aria-hidden />
                        {sync.isPending && sync.variables === position.job_id ? 'Updating…' : 'Update from opening'}
                      </Button>
                    </div>
                  )}
                  <details>
                    <summary className="w-fit cursor-pointer py-2.5 font-bold text-primary underline underline-offset-4">
                      See the details<span className="sr-only"> of {getTitle(position)}</span>
                    </summary>
                    <div className="flex flex-col gap-2 pt-2">
                      <OpeningDetails opening={position} />
                      {setup && <PositionSetupView campaignId={campaign.id} position={position} setup={setup} />}
                      <EditOpeningLink id={position.job_id} title={getTitle(position)} />
                    </div>
                  </details>
                </div>
                <RowMenu label={`Actions for ${getTitle(position)}`}>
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
          <p>Who do you want to hire? Choose at least one of your openings.</p>
          {addButton}
        </div>
      )}
      {!canAdd && <p className="text-muted-foreground">A campaign can have {MAX_POSITIONS} positions at most.</p>}

      <Modal
        open={dialog?.type === 'choose'}
        onOpenChange={(isOpen) => !isOpen && close()}
        size="lg"
        title="Choose an opening"
      >
        <SavedPositionPicker usedIds={positions.map(({ job_id }) => job_id)} onAdd={add} />
      </Modal>
      <ConfirmDialog
        open={dialog?.type === 'remove'}
        onOpenChange={(isOpen) => !isOpen && close()}
        title={dialog?.type === 'remove' ? `Remove ${getTitle(dialog.position)}?` : ''}
        description="It leaves this campaign. The opening itself stays, so you can choose it again later."
        confirmLabel="Remove position"
        isConfirming={update.isPending}
        onConfirm={() => dialog?.type === 'remove' && remove(dialog.position)}
      />
    </section>
  );
}
