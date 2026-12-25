import { FileTextIcon, QuoteIcon, UserCheckIcon } from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

import { LandingSection, Lead, SectionTitle } from './landingSection';
import { ScoreRing } from './scoreRing';

const SCORES = [
  {
    skill: 'API design',
    score: 5,
    reason: 'Named the risk and gave a safe way to handle repeat requests.',
    quote: {
      before: 'I would ',
      key: 'save a key with each payment',
      after: ', so the second request returns the first result.',
    },
  },
  { skill: 'Docker', score: 2, reason: 'Has read about it but not used it at work. One hint was given.' },
];

const POINTS = [
  { Icon: QuoteIcon, title: 'Their own words', text: 'Quotes from the answers sit next to the scores.' },
  { Icon: FileTextIcon, title: 'Full transcript', text: 'If you disagree with a score, check what was said.' },
  { Icon: UserCheckIcon, title: 'A person decides', text: 'The AI never hires or rejects anyone.' },
];

const DECISIONS = [
  { label: 'Shortlist', variant: 'success' },
  { label: 'Hold', variant: 'warning' },
  { label: 'Reject', variant: 'destructive' },
] as const;

export function ReportSection() {
  return (
    <LandingSection
      id="report"
      labelledBy="report-title"
      className="relative isolate overflow-hidden bg-primary text-primary-foreground"
    >
      <span
        aria-hidden
        data-parallax
        className="absolute -bottom-50 -left-40 -z-10 size-120 rounded-full bg-primary-hover"
      />
      <div className="grid items-center gap-10 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-18">
        {/* First in the code, so the headings are read in order. The design shows the example first. */}
        <div className="order-last flex flex-col gap-6">
          <SectionTitle id="report-title">Every score comes with a reason</SectionTitle>
          <Lead>You see why a candidate got each score, not only the number.</Lead>
          <ul className="flex flex-col gap-4">
            {POINTS.map(({ Icon, title, text }) => (
              <li key={title} data-reveal className="flex items-start gap-4">
                <span className="flex size-12 shrink-0 items-center justify-center rounded-full bg-sun text-sun-foreground">
                  <Icon aria-hidden className="size-6" />
                </span>
                <div>
                  <h3 className="text-lg">{title}</h3>
                  <p>{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <div role="group" aria-label="Example report" data-reveal className="relative min-w-0">
          <div className="flex flex-col gap-6 rounded-xl bg-card p-5 text-card-foreground md:p-8">
            <div className="flex items-center gap-5">
              <ScoreRing score={83} className="size-24 shrink-0 md:size-31" />
              <div className="flex min-w-0 flex-col gap-1">
                <p className="text-muted-foreground">Example report</p>
                <h3 className="text-2xl leading-[1.3]">Strong on API design and clear under pressure</h3>
              </div>
            </div>
            {SCORES.map(({ skill, score, reason, quote }) => (
              <div key={skill} className="flex flex-col gap-2">
                <div className="flex items-center justify-between gap-3">
                  <h4 className="text-lg font-bold">{skill}</h4>
                  <strong className="tabular-nums">{score} of 5</strong>
                </div>
                {/* Decoration: the score is in the line above. */}
                <div aria-hidden className="grid grid-cols-5 gap-1.5">
                  {[1, 2, 3, 4, 5].map((step) => (
                    <span key={step} className="h-3.5 overflow-hidden rounded-full bg-border">
                      {step <= score && (
                        <span data-motion="grow" className="block h-full">
                          <span
                            className="block h-full rounded-full bg-primary motion-safe:animate-blink-step"
                            style={{ animationDelay: `${step * 0.2}s` }}
                          />
                        </span>
                      )}
                    </span>
                  ))}
                </div>
                <p>{reason}</p>
                {quote && (
                  <blockquote className="rounded-lg border-s-4 border-sun bg-muted px-3.5 py-2.5">
                    “{quote.before}
                    <mark className="bg-linear-to-r from-sun-soft to-sun-soft bg-size-[100%_100%] bg-no-repeat font-bold text-foreground motion-safe:animate-highlight">
                      {quote.key}
                    </mark>
                    {quote.after}”
                  </blockquote>
                )}
              </div>
            ))}
            <div className="flex flex-wrap items-center gap-3 border-t pt-4">
              <strong>Then you decide:</strong>
              {DECISIONS.map(({ label, variant }, index) => (
                <Badge
                  key={label}
                  variant={variant}
                  className={cn('motion-safe:animate-step')}
                  style={{ animationDelay: `${index * 2 - 6}s` }}
                >
                  {label}
                </Badge>
              ))}
            </div>
          </div>
        </div>
      </div>
    </LandingSection>
  );
}
