import { Panel } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { Badge } from '@/components/ui/badge';
import { formatDay } from '@/lib/formatDate';

import type { CreditPack } from '../../types';

function Pack({ pack }: { pack: CreditPack }) {
  const { plan_name, credits_left, credits_total, is_blocked, ends_at } = pack;
  return (
    <li className="space-y-2">
      <ProgressBar
        value={credits_total ? (credits_left / credits_total) * 100 : 0}
        label={`Credits left of ${plan_name}`}
      />
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <strong className="min-w-0 wrap-break-word tabular-nums">
          {plan_name}, {credits_left} of {credits_total} left
        </strong>
        <span className="tabular-nums">{ends_at ? `Use by ${formatDay(ends_at)}` : 'No end date'}</span>
      </div>
      {is_blocked && (
        <p className="flex flex-wrap items-center gap-2">
          <Badge variant="warning">Payment overdue</Badge>
          These credits can be used again once we receive the payment.
        </p>
      )}
    </li>
  );
}

export function CreditsPanel({ creditsLeft, packs }: { creditsLeft: number; packs: CreditPack[] }) {
  return (
    <Panel tone="mint" aria-labelledby="credits-title">
      <h2 id="credits-title">Credits left</h2>
      <p className="text-6xl font-extrabold tabular-nums">{creditsLeft.toLocaleString('en-IN')}</p>
      {packs.length > 0 ? (
        <ul aria-label="Your plans" className="flex flex-col gap-5">
          {packs.map((pack) => (
            <Pack key={pack.id} pack={pack} />
          ))}
        </ul>
      ) : (
        <p>No plan is running. Buy credits to start new interviews.</p>
      )}
      <p className="text-sm">
        1 credit is 1 interview. It is used when the candidate starts. If you buy more, the credits that end first are
        used first.
      </p>
    </Panel>
  );
}
