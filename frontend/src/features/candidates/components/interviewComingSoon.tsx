import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';

/** Holds the place of the invite until the API can send interviews to a candidate added by hand. */
export function InterviewComingSoon() {
  return (
    <Panel as="aside" aria-label="Send the interview" className="items-start">
      <Badge variant="sun">Coming soon</Badge>
      <h2>Send the interview</h2>
      <p>Soon you can send an interview link from here, or set up three computers in your office.</p>
    </Panel>
  );
}
