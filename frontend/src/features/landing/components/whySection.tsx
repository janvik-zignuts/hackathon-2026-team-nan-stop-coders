import { CalendarClockIcon, FileQuestionIcon, ScaleIcon } from 'lucide-react';

import { LandingSection, Lead, SectionTitle } from './landingSection';

const CHANGES = [
  {
    Icon: CalendarClockIcon,
    before: 'First interviews fill the calendar of your best people.',
    after: 'Candidates take the interview by themselves, in the time you offer. Your team reads the results.',
  },
  {
    Icon: ScaleIcon,
    before: 'Every interviewer asks something else, so candidates are hard to compare.',
    after: 'Everyone who applies for a job is scored on the same skills, with the shares you set.',
  },
  {
    Icon: FileQuestionIcon,
    before: 'Notes say “good candidate”, and nobody remembers why.',
    after: 'Every mark comes with a reason and the candidate’s own words.',
  },
];

export function WhySection() {
  return (
    <LandingSection id="why" labelledBy="why-title" className="relative isolate overflow-hidden">
      {/* Decoration that drifts while the section passes. */}
      <span aria-hidden data-drift={40} className="absolute top-10 -right-24 -z-10 size-64 rounded-full bg-sun-soft" />
      <span
        aria-hidden
        data-drift={70}
        className="absolute bottom-4 -left-20 -z-10 size-44 rounded-full bg-coral-soft"
      />
      <div className="flex flex-col gap-8 md:gap-12">
        <div className="flex max-w-180 flex-col gap-3">
          <SectionTitle id="why-title">The first round of hiring takes the most time</SectionTitle>
          <Lead>
            Verviq is an interview service for organisations. It runs the first rounds for you and leaves the decision
            with your team.
          </Lead>
        </div>
        <ul className="flex flex-col gap-4">
          {CHANGES.map(({ Icon, before, after }) => (
            <li
              key={before}
              data-reveal
              className="grid items-stretch overflow-hidden rounded-xl md:grid-cols-[minmax(0,1fr)_4.5rem_minmax(0,1.15fr)]"
            >
              <div className="flex flex-col gap-1.5 rounded-xl border bg-background p-5 md:p-7">
                <span className="text-sm font-bold text-muted-foreground">Today</span>
                <p>{before}</p>
              </div>
              <span aria-hidden className="flex items-center justify-center py-2">
                <svg viewBox="0 0 72 32" className="h-8 w-18 rotate-90 md:rotate-0">
                  <path
                    data-motion="draw"
                    pathLength={100}
                    strokeDasharray={100}
                    d="M8 16h54M50 6l12 10-12 10"
                    fill="none"
                    strokeWidth={5}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="stroke-coral"
                  />
                </svg>
              </span>
              <div className="flex items-start gap-4 rounded-xl bg-secondary p-5 md:p-7">
                <span className="flex size-12 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
                  <Icon aria-hidden className="size-6" />
                </span>
                <div className="flex flex-col gap-1.5">
                  <span className="text-sm font-bold text-primary">With Verviq</span>
                  <p className="text-lg/normal font-bold">{after}</p>
                </div>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </LandingSection>
  );
}
