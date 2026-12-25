import type { Metadata } from 'next';

import { AskSection } from '@/features/landing/components/askSection';
import { CandidatesSection } from '@/features/landing/components/candidatesSection';
import { ClosingSection } from '@/features/landing/components/closingSection';
import { ControlSection } from '@/features/landing/components/controlSection';
import { FactsStrip } from '@/features/landing/components/factsStrip';
import { FaqSection } from '@/features/landing/components/faqSection';
import { FieldsSection } from '@/features/landing/components/fieldsSection';
import { HeroSection } from '@/features/landing/components/heroSection';
import { JourneySection } from '@/features/landing/components/journeySection';
import { LandingFooter } from '@/features/landing/components/landingFooter';
import { LandingHeader } from '@/features/landing/components/landingHeader';
import { LandingMotion } from '@/features/landing/components/landingMotion';
import { PlansSection } from '@/features/landing/components/plansSection';
import { ReportSection } from '@/features/landing/components/reportSection';
import { RoundsSection } from '@/features/landing/components/roundsSection';
import { WhySection } from '@/features/landing/components/whySection';

const TITLE = 'Verviq AI | AI interviews and online tests for hiring teams';
const DESCRIPTION =
  'Verviq runs first interviews for organisations in any field. Candidates apply with one link, take a test and speak with AI interviewers. You get scores with reasons, and your team decides.';

export const metadata: Metadata = {
  title: { absolute: TITLE },
  description: DESCRIPTION,
  openGraph: { type: 'website', siteName: 'Verviq AI', locale: 'en_IN', title: TITLE, description: DESCRIPTION },
  twitter: { card: 'summary', title: TITLE, description: DESCRIPTION },
};

export default function HomePage() {
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:start-4 focus:top-4 focus:z-50 focus:rounded-full focus:bg-sun focus:px-5 focus:py-3 focus:font-extrabold focus:text-sun-foreground"
      >
        Skip to the main content
      </a>
      <LandingHeader />
      <main id="main" tabIndex={-1} className="outline-none">
        <LandingMotion>
          <HeroSection />
          <FactsStrip />
          <WhySection />
          <JourneySection />
          <FieldsSection />
          <AskSection />
          <RoundsSection />
          <ReportSection />
          <ControlSection />
          <CandidatesSection />
          <PlansSection />
          <FaqSection />
          <ClosingSection />
        </LandingMotion>
      </main>
      <LandingFooter />
    </>
  );
}
