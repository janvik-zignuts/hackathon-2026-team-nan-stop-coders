import Link from 'next/link';

import { Button } from '@/components/ui/button';

import { InterviewPanelArt } from './interviewPanelArt';
import { Container } from './landingSection';

export function HeroSection() {
  return (
    <section
      aria-labelledby="hero-title"
      className="relative isolate overflow-hidden bg-primary text-primary-foreground"
    >
      <span
        aria-hidden
        data-parallax
        className="absolute -top-60 -right-35 -z-10 size-130 rounded-full bg-primary-hover"
      />
      <Container className="grid items-end gap-9 pt-11 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)] lg:gap-12 lg:pt-20">
        <div className="flex flex-col items-start gap-6 lg:pb-22">
          <h1 id="hero-title" className="text-hero-sm md:text-hero">
            Three AI interviewers ask. You decide who to hire.
          </h1>
          <p className="text-lg/normal md:text-xl/normal">
            Send candidates a link. They speak with an HR interviewer, a field expert and a manager. You get a scored
            report with a reason for every score.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button
              variant="sun"
              nativeButton={false}
              render={<Link href="/register" />}
              className="focus-visible:outline-primary-foreground"
            >
              Register your organisation
            </Button>
            <Button
              variant="outline"
              nativeButton={false}
              // A plain link: Lenis scrolls to it.
              render={<a href="#how" />}
              className="text-foreground focus-visible:outline-primary-foreground"
            >
              See how it works
            </Button>
          </div>
        </div>
        <InterviewPanelArt className="mx-auto h-auto w-full max-w-160" />
      </Container>
    </section>
  );
}
