import { AskPanel } from './askPanel';
import { LandingSection, Lead, SectionTitle } from './landingSection';

export function AskSection() {
  return (
    <LandingSection id="ask" labelledBy="ask-title" className="bg-secondary">
      <div className="flex flex-col gap-6">
        <div className="flex max-w-180 flex-col gap-2">
          <SectionTitle id="ask-title">Pick a field and see what they ask</SectionTitle>
          <Lead>
            Every candidate for a job is scored on the same points. Three interviewers ask and follow up, and you decide
            who to hire.
          </Lead>
        </div>
        <AskPanel />
      </div>
    </LandingSection>
  );
}
