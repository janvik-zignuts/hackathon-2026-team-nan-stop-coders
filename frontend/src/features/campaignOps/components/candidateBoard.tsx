'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { getStageDisplay, type Stage, STAGES } from '@/lib/candidateStage';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';
import { cn } from '@/lib/utils';

import { useBoard } from '../api/hooks/useBoard';
import type { BoardParams } from '../api/campaignsService';
import { scoreText } from '../display';
import { type ApplicationItem, type DecisionOutcome } from '../types';
import { DecisionDialog, type PersonToDecide } from './decisionDialog';

/** What dropping someone on a column means. null: nobody moves back. */
function outcomeFor(from: Stage, to: Stage): DecisionOutcome | null {
  if (to === 'rejected') return 'reject';
  if (to === 'selected') return 'select';
  return STAGES.indexOf(to) > STAGES.indexOf(from) ? 'move_forward' : null;
}

const isDecided = (stage: Stage) => stage === 'selected' || stage === 'rejected';

/** Everyone by stage. Moving a card opens the decision, so nobody is moved without a reason. */
export function CandidateBoard({ campaignId, params }: { campaignId: string; params: BoardParams }) {
  const board = useBoard(campaignId, params);
  const { can } = usePermissions();
  const canDecide = can('reports.decide');
  const [dragged, setDragged] = useState<ApplicationItem | null>(null);
  const [over, setOver] = useState<Stage | null>(null);
  const [deciding, setDeciding] = useState<PersonToDecide | null>(null);

  const drop = (to: Stage) => {
    setOver(null);
    setDragged(null);
    if (!dragged || dragged.stage === to) return;
    const outcome = outcomeFor(dragged.stage, to);
    if (!outcome) return notify.info('People cannot move back to an earlier stage.');
    setDeciding({ id: dragged.id, name: dragged.name, outcome });
  };

  return (
    <AsyncContent
      data={board.data}
      error={board.error}
      onRetry={() => void board.refetch()}
      loadingLabel="Loading the board…"
    >
      {({ columns }) => (
        <>
          {canDecide && (
            <p className="text-muted-foreground">
              Drag a card to another column, or press &quot;Decide&quot;. You always confirm it first.
            </p>
          )}
          <div
            role="region"
            aria-label="Candidates by stage"
            tabIndex={0}
            aria-busy={board.isPlaceholderData}
            className="flex gap-4 overflow-x-auto pb-3 transition-opacity aria-busy:opacity-60"
          >
            {columns.map(({ stage, total, items }) => (
              <section
                key={stage}
                aria-labelledby={`board-${stage}`}
                className={cn(
                  'flex w-72 shrink-0 flex-col gap-3 rounded-xl border bg-muted p-3',
                  over === stage && dragged?.stage !== stage && 'border-primary',
                )}
                onDragOver={(event) => {
                  if (!dragged) return;
                  event.preventDefault();
                  setOver(stage);
                }}
                onDragLeave={(event) => {
                  if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOver(null);
                }}
                onDrop={(event) => {
                  event.preventDefault();
                  drop(stage);
                }}
              >
                <h3 id={`board-${stage}`} className="flex items-center justify-between gap-2 px-1">
                  {getStageDisplay(stage).label}
                  <span className="tabular-nums">{total}</span>
                </h3>
                <ul className="flex max-h-[32rem] flex-col gap-3 overflow-y-auto">
                  {items.map((item) => {
                    const canMove = canDecide && !isDecided(item.stage) && !item.withdrawn;
                    return (
                      <li
                        key={item.id}
                        draggable={canMove}
                        onDragStart={(event) => {
                          event.dataTransfer.effectAllowed = 'move';
                          event.dataTransfer.setData('text/plain', item.name);
                          setDragged(item);
                        }}
                        onDragEnd={() => {
                          setDragged(null);
                          setOver(null);
                        }}
                        className={cn(
                          'flex flex-col gap-1 rounded-lg border bg-card p-3',
                          canMove && 'cursor-grab',
                          dragged?.id === item.id && 'opacity-60',
                        )}
                      >
                        <TextLink
                          className="py-0 wrap-break-word"
                          draggable={false}
                          href={`/campaigns/${campaignId}/candidates/${item.id}`}
                        >
                          {item.name}
                        </TextLink>
                        <span className="text-muted-foreground">{item.job.title}</span>
                        <span>{scoreText(item.score?.total, item.marks_hidden)}</span>
                        <span className="text-sm">{item.next_action.text}</span>
                        <span className="flex flex-wrap items-center justify-between gap-2">
                          {item.on_hold ? <Badge variant="warning">On hold</Badge> : <span />}
                          {canMove && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => setDeciding({ id: item.id, name: item.name, outcome: null })}
                            >
                              Decide<span className="sr-only"> about {item.name}</span>
                            </Button>
                          )}
                        </span>
                      </li>
                    );
                  })}
                </ul>
                {!items.length && <p className="px-1 text-muted-foreground">Nobody</p>}
                {total > items.length && (
                  <p className="px-1 text-sm text-muted-foreground">The newest {items.length}. See all in the list.</p>
                )}
              </section>
            ))}
          </div>
          <DecisionDialog person={deciding} onClose={() => setDeciding(null)} />
        </>
      )}
    </AsyncContent>
  );
}
