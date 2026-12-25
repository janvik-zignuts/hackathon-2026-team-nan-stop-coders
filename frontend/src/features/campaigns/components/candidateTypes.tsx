import { KeyValueList } from '@/components/keyValueList';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';

const TYPES = [
  {
    tone: 'default',
    badge: 'Normal',
    variant: 'secondary',
    title: 'Normal candidate',
    text: 'Your team added this person for a job, without a campaign.',
    source: 'Referral',
  },
  {
    tone: 'sun',
    badge: 'Campaign',
    variant: 'plain',
    title: 'Campaign candidate',
    text: 'This person came in through a campaign. They used the link, or your team added them to it.',
    source: 'Public link',
  },
] as const;

export function CandidateTypes() {
  return (
    <section aria-labelledby="candidate-types" className="flex flex-col gap-4">
      <h2 id="candidate-types">Two types of candidate</h2>
      <div className="grid gap-4 md:grid-cols-2">
        {TYPES.map(({ tone, badge, variant, title, text, source }) => (
          <Panel key={title} as="div" tone={tone}>
            <Badge variant={variant}>{badge}</Badge>
            <h3>{title}</h3>
            <p>{text}</p>
            <KeyValueList
              items={[
                { label: 'Type', value: badge },
                { label: 'Source', value: source },
              ]}
            />
          </Panel>
        ))}
      </div>
      <p>
        Every application has a type and a source. One person can have both types, for example when your team adds them
        for one job and they apply for another through a campaign.
      </p>
    </section>
  );
}
