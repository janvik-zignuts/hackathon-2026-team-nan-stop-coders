import { ProgressBar } from '@/components/progressBar';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { FULL_SHARE, sumShares } from '../../schema';

type ShareTotalProps = {
  shares: readonly string[];
  /** "shares" or "marks". */
  noun?: 'shares' | 'marks';
  onSplit?: () => void;
};

/** What the shares make together, and what is missing to 100. */
export function ShareTotal({ shares, noun = 'shares', onSplit }: ShareTotalProps) {
  const total = sumShares(shares);
  const difference = FULL_SHARE - total;
  const unit = noun === 'shares' ? '%' : '';
  const advice = difference > 0 ? `Add ${difference}${unit} more.` : `Take away ${-difference}${unit}.`;
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-muted p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p role="status" className={cn('font-bold tabular-nums', difference !== 0 && 'text-warning-foreground')}>
          The {noun} add up to {total}
          {unit}
          {difference !== 0 && `. ${advice}`}
        </p>
        {onSplit && shares.length > 1 && (
          <Button type="button" variant="outline" size="sm" onClick={onSplit}>
            Split evenly
          </Button>
        )}
      </div>
      <ProgressBar value={total} label={`Total of the ${noun}`} />
    </div>
  );
}
