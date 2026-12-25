import { KeyValueList } from '@/components/keyValueList';
import { Panel } from '@/components/panel';
import { ScoreRing } from '@/components/scoreRing';
import { formatDay } from '@/lib/formatDate';

import type { Credits } from '../types';

export function CreditsPanel({ credits: { total, used, useBy } }: { credits: Credits }) {
  const left = total - used;
  return (
    <Panel tone="mint" className="flex-row flex-wrap items-center gap-7">
      <ScoreRing
        percent={Math.round((left / total) * 100)}
        value={left}
        caption="credits left"
        label={`${left} credits left`}
        size={168}
      />
      <div className="flex min-w-0 flex-[1_1_17.5rem] flex-col gap-4">
        <h2>You can run {left} more interviews</h2>
        <p>One credit is used each time a candidate starts an interview. Unopened invites cost nothing.</p>
        <KeyValueList
          className="max-w-105"
          items={[
            { label: 'In your plan', value: total },
            { label: 'Used so far', value: used },
            { label: 'Left', value: left },
            { label: 'Use them by', value: formatDay(useBy) },
          ]}
        />
      </div>
    </Panel>
  );
}
