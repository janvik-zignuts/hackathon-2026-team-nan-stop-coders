import { Badge } from '@/components/ui/badge';

const TYPES = [
  { label: 'Normal', variant: 'secondary', text: 'Your team added them for a job.' },
  { label: 'Campaign', variant: 'sun', text: 'They came in through a campaign.' },
] as const;

/** A short key to the two types. One person can have both, one for each application. */
export function CandidateTypes() {
  return (
    <section
      aria-labelledby="candidate-types"
      className="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-lg border px-4 py-3 text-sm"
    >
      <h2 id="candidate-types" className="text-sm font-bold">
        Candidate types
      </h2>
      <dl className="flex flex-wrap gap-x-6 gap-y-2">
        {TYPES.map(({ label, variant, text }) => (
          <div key={label} className="flex flex-wrap items-center gap-2">
            <dt>
              <Badge variant={variant}>{label}</Badge>
            </dt>
            <dd className="text-muted-foreground">{text}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
