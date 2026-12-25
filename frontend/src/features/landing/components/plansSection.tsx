import { LandingSection, Lead, SectionTitle } from './landingSection';
import { PlanPicker } from './planPicker';

export function PlansSection() {
  return (
    <LandingSection id="plans" labelledBy="plans-title" className="pt-0 md:pt-0">
      <div className="flex flex-col gap-8">
        <div className="flex max-w-180 flex-col gap-2">
          <SectionTitle id="plans-title">Pay for the interviews you run</SectionTitle>
          <Lead>1 credit is 1 interview. It is used only when the candidate starts.</Lead>
        </div>
        <PlanPicker />
      </div>
    </LandingSection>
  );
}
