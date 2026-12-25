import { KeyValueList } from '@/components/keyValueList';
import { Panel } from '@/components/panel';

const OPENING_SECONDS = 60;
const CLOSING_SECONDS = 45;

function formatLength(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return [minutes && `${minutes} min`, rest && `${rest} sec`].filter(Boolean).join(' ') || '0 min';
}

/** How the time is shared. The open part is what the fixed turns leave over. */
export function TurnPlan({ people, minutes }: { people: number; minutes: number }) {
  const open = Math.max(0, minutes * 60 - people * (OPENING_SECONDS + CLOSING_SECONDS));
  return (
    <Panel tone="sun" aria-labelledby="turns-title">
      <h2 id="turns-title">Everyone gets a fair turn</h2>
      <p>The AI moderator opens the topic, gives each person equal time, keeps the clock and closes.</p>
      <KeyValueList
        items={[
          { label: 'Opening turns', value: `${people} × ${formatLength(OPENING_SECONDS)}` },
          { label: 'Open discussion', value: formatLength(open) },
          { label: 'Closing turns', value: `${people} × ${formatLength(CLOSING_SECONDS)}` },
          { label: 'Total', value: `${minutes} min` },
        ]}
      />
    </Panel>
  );
}
