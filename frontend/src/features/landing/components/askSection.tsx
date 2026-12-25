import { AskPanel } from './askPanel';
import { LandingSection, Lead, SectionTitle } from './landingSection';

export function AskSection() {
  return (
    <LandingSection id="ask" labelledBy="ask-title" className="bg-secondary">
      <div className="flex flex-col gap-6">
        <div className="flex max-w-180 flex-col gap-2">
          <SectionTitle id="ask-title">Meet the interviewers: pick a field and listen in</SectionTitle>
          <Lead>
            Every candidate is met by an HR interviewer, a field expert and a manager. These are examples: the real
            questions come from your job description, and you can edit them.
          </Lead>
        </div>
        <AskPanel />
      </div>
    </LandingSection>
  );
}
