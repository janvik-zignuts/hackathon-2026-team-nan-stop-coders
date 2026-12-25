import { LineList } from '@/components/lineList';
import { Panel } from '@/components/panel';
import { plural } from '@/lib/plural';
import { cn } from '@/lib/utils';

import type { Report, ReportRound } from '../types';

// One for each round, in turn. The name beside it says which round it is.
const COLOURS = ['bg-primary', 'bg-coral', 'bg-sun', 'bg-primary/50', 'bg-coral-soft', 'bg-sun-soft'];

function describe(round: ReportRound): string[] {
  if (round.left_out) return ['Left out, so it does not count'];
  const { parts } = round;
  return [
    `Counts for ${round.share}%${round.points === null ? '' : `, ${round.points} points`}`,
    parts
      ? `Interview ${parts.interview ?? 'not scored'}, discussion ${parts.discussion ?? 'not scored'} (${parts.discussion_weight}% of this round)`
      : '',
    round.answers_to_mark ? `${plural(round.answers_to_mark, 'answer')} to mark` : '',
    round.not_asked ? `${plural(round.not_asked, 'question')} not asked, because the time ran out` : '',
    round.below_pass_mark ? `Below the pass mark of ${round.pass_mark}` : '',
  ].filter(Boolean);
}

/** The total is the API's. The points are rounded for each round, so their sum can differ a little. */
export function ScoreBreakdown({ rounds, total }: { rounds: Report['rounds']; total: number | null }) {
  const rows = rounds.map((round, index) => ({ ...round, colour: COLOURS[index % COLOURS.length] }));
  return (
    <Panel as="aside" aria-labelledby="score-title">
      <h2 id="score-title">How the score adds up</h2>
      <div aria-hidden className="flex h-3.5 gap-1 overflow-hidden rounded-full">
        {rows.map(
          ({ step_id: id, share, colour, left_out: isLeftOut }) =>
            !isLeftOut && share > 0 && <span key={id} className={colour} style={{ width: `${share}%` }} />,
        )}
      </div>
      <LineList>
        {rows.map((round) => (
          <li key={round.step_id} className="flex items-start justify-between gap-4">
            <span className="flex min-w-0 items-start gap-2.5">
              <span
                aria-hidden
                className={cn('mt-1 size-3.5 shrink-0 rounded-sm', round.left_out ? 'bg-border' : round.colour)}
              />
              <span className="min-w-0 wrap-break-word">
                {round.name}
                {describe(round).map((line) => (
                  <span key={line} className="block text-sm text-muted-foreground tabular-nums">
                    {line}
                  </span>
                ))}
              </span>
            </span>
            <strong className="shrink-0 tabular-nums">
              {round.score ?? (round.left_out ? 'None' : round.finished ? 'No score yet' : 'Not finished')}
            </strong>
          </li>
        ))}
        <li className="flex justify-between gap-4">
          <strong>Overall</strong>
          <strong className="tabular-nums">{total === null ? 'Not complete' : `${total} of 100`}</strong>
        </li>
      </LineList>
      <p className="text-muted-foreground">
        {total === null
          ? 'The total appears when every round that counts has a score.'
          : 'The reasons and answers matter more than the number.'}
      </p>
    </Panel>
  );
}
