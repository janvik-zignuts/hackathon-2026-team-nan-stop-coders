import { Badge } from '@/components/ui/badge';

import { LandingSection, Lead, SectionTitle } from './landingSection';
import { ScoreRing } from './scoreRing';

const SCORES = [
  {
    skill: 'API design',
    score: 5,
    reason: 'Named the risk and gave a safe way to handle repeat requests.',
    quote: '“I would save a key with each payment, so the second request returns the first result.”',
  },
  { skill: 'Docker', score: 2, reason: 'Has read about it but not used it at work. One hint was given.' },
];

export function ReportSection() {
  return (
    <LandingSection id="report" labelledBy="report-title" className="bg-muted">
      <div className="grid items-center gap-8 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)] lg:gap-18">
        {/* First in the code, so the headings are read in order. The design shows the example first. */}
        <div className="order-last flex flex-col gap-6">
          <SectionTitle id="report-title">Every score comes with a reason</SectionTitle>
          <Lead>
            Read the candidate’s own words next to each score. If you disagree, the full transcript is there to check.
          </Lead>
          <div data-reveal className="flex flex-col gap-2">
            <strong className="text-lg">Then a person decides</strong>
            <div className="flex flex-wrap gap-2">
              <Badge variant="success">Shortlist</Badge>
              <Badge variant="warning">Hold</Badge>
              <Badge variant="destructive">Reject</Badge>
            </div>
            <p>The AI never hires or rejects anyone.</p>
          </div>
        </div>
        <div
          role="group"
          aria-label="Example report"
          data-reveal
          className="flex min-w-0 flex-col gap-6 rounded-xl border bg-card p-5 md:p-8"
        >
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
              <div aria-hidden className="h-3.5 overflow-hidden rounded-full bg-border">
                <div
                  data-motion="grow"
                  className="h-full rounded-full bg-primary"
                  style={{ width: `${(score / 5) * 100}%` }}
                />
              </div>
              <p>{reason}</p>
              {quote && <blockquote className="rounded-lg bg-muted px-3.5 py-2.5">{quote}</blockquote>}
            </div>
          ))}
        </div>
      </div>
    </LandingSection>
  );
}
