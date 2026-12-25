import { PlusIcon, Trash2Icon } from 'lucide-react';

import { LineList } from '@/components/lineList';
import { Panel } from '@/components/panel';
import { PercentStepper } from '@/components/percentStepper';
import { RowAction } from '@/components/rowActions';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import type { Round } from '../types';

/** One colour for each round, in order. It also sets the largest number of rounds. */
const ROUND_COLORS = ['bg-primary', 'bg-sun', 'bg-coral', 'bg-input', 'bg-foreground'];

function getTotalMessage(total: number): string {
  if (total === 100) return 'Total 100%. Ready to save';
  return total < 100 ? `Total ${total}%. Add ${100 - total} more` : `Total ${total}%. Remove ${total - 100}`;
}

type RoundsPanelProps = {
  rounds: Round[];
  canEdit: boolean;
  isSaving: boolean;
  onWeightChange: (id: string, weight: number) => void;
  onRemove: (id: string) => void;
  onAdd: () => void;
  onSave: () => void;
};

export function RoundsPanel({ rounds, canEdit, isSaving, onWeightChange, onRemove, onAdd, onSave }: RoundsPanelProps) {
  const total = rounds.reduce((sum, { weight }) => sum + weight, 0);
  const isComplete = total === 100;

  return (
    <Panel aria-labelledby="rounds-title">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="rounds-title">Rounds and scoring weights</h2>
        <Badge role="status" variant={isComplete ? 'success' : 'warning'} className="tabular-nums">
          {getTotalMessage(total)}
        </Badge>
      </div>
      <div aria-hidden className="flex h-7 gap-0.5">
        {rounds.map(({ id, weight }, index) => (
          <span
            key={id}
            className={cn('rounded-[4px] transition-[width] motion-reduce:transition-none', ROUND_COLORS[index])}
            style={{ width: `${(weight / Math.max(total, 100)) * 100}%` }}
          />
        ))}
      </div>
      <LineList>
        {rounds.map((round, index) => (
          <li key={round.id} className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex min-w-0 flex-[1_1_15rem] items-start gap-3">
              <span aria-hidden className={cn('mt-1.5 size-4 shrink-0 rounded-[5px]', ROUND_COLORS[index])} />
              <div className="min-w-0">
                <strong className="text-lg break-words">{round.name}</strong>
                <p className="break-words text-muted-foreground">
                  {round.minutes} min. {round.description}
                </p>
                {canEdit && round.hasCodingTest && <TextLink href="/templates/coding">Choose coding problems</TextLink>}
              </div>
            </div>
            {canEdit ? (
              <div className="flex flex-wrap items-center gap-2">
                {round.isCustom && (
                  <RowAction icon={<Trash2Icon />} isDanger onClick={() => onRemove(round.id)}>
                    Remove <span className="sr-only">{round.name}</span>
                  </RowAction>
                )}
                <PercentStepper
                  label={`${round.name} weight`}
                  value={round.weight}
                  onValueChange={(weight) => onWeightChange(round.id, weight)}
                />
              </div>
            ) : (
              <strong className="text-lg tabular-nums">{round.weight}%</strong>
            )}
          </li>
        ))}
      </LineList>
      {canEdit && (
        <div className="flex flex-wrap gap-3">
          <Button type="button" variant="outline" disabled={rounds.length >= ROUND_COLORS.length} onClick={onAdd}>
            <PlusIcon aria-hidden />
            Add a round
          </Button>
          <Button type="button" disabled={!isComplete || isSaving} aria-busy={isSaving} onClick={onSave}>
            Save template
          </Button>
        </div>
      )}
    </Panel>
  );
}
