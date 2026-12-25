import { LandingSection, Lead, SectionTitle } from './landingSection';
import { PlanPicker } from './planPicker';

export function PlansSection() {
  return (
    <LandingSection id="plans" labelledBy="plans-title" className="bg-muted">
      <div className="flex flex-col gap-8 md:gap-10">
        <div className="mx-auto flex max-w-180 flex-col gap-3 text-center">
          <SectionTitle id="plans-title">Pay for the interviews you run</SectionTitle>
          <Lead>1 credit is 1 interview. It is used only when the candidate starts.</Lead>
        </div>
        <PlanPicker />
      </div>
    </LandingSection>
  );
}
