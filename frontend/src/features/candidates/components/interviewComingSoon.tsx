import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';

/** Holds the place of the interview on three computers until the API supports it. */
export function InterviewComingSoon() {
  return (
    <Panel as="aside" aria-label="Three computers" className="items-start">
      <Badge variant="sun">Coming soon</Badge>
      <h2>One interviewer on each computer</h2>
      <p>Soon you can set up three computers in your office. Until then, create an interview link on the profile.</p>
    </Panel>
  );
}
