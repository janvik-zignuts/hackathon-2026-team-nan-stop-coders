import { FaqList } from './faqList';
import { LandingSection, SectionTitle } from './landingSection';

export function FaqSection() {
  return (
    <LandingSection id="faq" labelledBy="faq-title" className="pt-0 md:pt-0">
      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)] lg:gap-18">
        {/* Follows the scroll beside the questions and stops at the last one. */}
        <SectionTitle id="faq-title" className="lg:sticky lg:top-24">
          Questions before you start
        </SectionTitle>
        <FaqList />
      </div>
    </LandingSection>
  );
}
