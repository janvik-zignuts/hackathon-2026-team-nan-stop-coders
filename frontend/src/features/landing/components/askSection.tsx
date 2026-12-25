import { AskPanel } from './askPanel';
import { LandingSection, Lead, SectionTitle } from './landingSection';

export function AskSection() {
  return (
    <LandingSection id="ask" labelledBy="ask-title" className="bg-secondary">
      <div className="flex flex-col gap-6">
        <div className="flex max-w-180 flex-col gap-2">
          <SectionTitle id="ask-title">Pick a field and see what they ask</SectionTitle>
          <Lead>
            One interviewer speaks at a time. They follow up on answers and give a hint when a candidate is stuck.
          </Lead>
        </div>
        <AskPanel />
      </div>
    </LandingSection>
  );
}
