import { Panel } from '@/components/panel';
import { Steps } from '@/components/steps';

import { getCreditMessage } from '../../display';
import type { BillingOverview } from '../../types';

const STEPS = ['Get free credits', 'Run interviews', 'Buy more credits'] as const;
const CURRENT_STEP = { free: 1, freeUsed: 2 } as const;

/** Where an organisation on the Free plan stands: free credits first, then it buys its own. */
export function CreditFlowPanel({ billing }: { billing: BillingOverview }) {
  const message = getCreditMessage(billing);
  if (message?.stage !== 'free' && message?.stage !== 'freeUsed') return null;

  return (
    <Panel aria-labelledby="credit-flow-title">
      <div className="space-y-1">
        <h2 id="credit-flow-title" className="text-xl">
          {message.title}
        </h2>
        <p>{message.description}</p>
      </div>
      <Steps steps={STEPS} current={CURRENT_STEP[message.stage]} />
    </Panel>
  );
}
