import type { Metadata } from 'next';

import { AskSection } from '@/features/landing/components/askSection';
import { CandidatesSection } from '@/features/landing/components/candidatesSection';
import { ClosingSection } from '@/features/landing/components/closingSection';
import { FaqSection } from '@/features/landing/components/faqSection';
import { HeroSection } from '@/features/landing/components/heroSection';
import { LandingFooter } from '@/features/landing/components/landingFooter';
import { LandingHeader } from '@/features/landing/components/landingHeader';
import { LandingMotion } from '@/features/landing/components/landingMotion';
import { PlansSection } from '@/features/landing/components/plansSection';
import { ReportSection } from '@/features/landing/components/reportSection';
import { RoundsSection } from '@/features/landing/components/roundsSection';
import { StepsSection } from '@/features/landing/components/stepsSection';

export const metadata: Metadata = {
  title: { absolute: 'Verviq AI | Three AI interviewers ask. You decide who to hire.' },
  description:
    'Send candidates a link. They speak with three AI interviewers, and you get a scored report with a reason for every score.',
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
          <StepsSection />
          <AskSection />
          <RoundsSection />
          <ReportSection />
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
