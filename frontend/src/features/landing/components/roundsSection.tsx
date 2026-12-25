import { cn } from '@/lib/utils';

import { LandingSection, Lead, SectionTitle } from './landingSection';

const ROUNDS = [
  {
    name: 'Interview',
    percent: 50,
    color: 'bg-primary',
    text: '30 min. Three interviewers, by voice, with captions on screen.',
  },
  {
    name: 'Practical task',
    percent: 30,
    color: 'bg-sun',
    text: '15 min. A written task, case study or code for the field.',
  },
  {
    name: 'Group discussion',
    percent: 20,
    color: 'bg-coral',
    text: '15 min. Three to six people, with an AI host who gives turns and keeps time.',
  },
];

export function RoundsSection() {
  return (
    <LandingSection labelledBy="rounds-title">
      <div className="grid items-center gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)] lg:gap-18">
        <div className="flex flex-col gap-4">
          <SectionTitle id="rounds-title">More than one conversation</SectionTitle>
          <Lead>
            Use one round or all three. You choose how much each one counts, and every candidate for the job is scored
            on the same points.
          </Lead>
        </div>
        <div className="flex flex-col gap-6">
          <p className="text-muted-foreground">Example: Backend developer, 60 minutes</p>
          {/* Decoration: the list below says the same in words. */}
          <div aria-hidden className="flex h-9 gap-0.5">
            {ROUNDS.map(({ name, percent, color }) => (
              <span
                key={name}
                data-motion="grow"
                className={cn('rounded-sm', color)}
                style={{ width: `${percent}%` }}
              />
            ))}
          </div>
          <ul className="divide-y">
            {ROUNDS.map(({ name, percent, color, text }) => (
              <li
                key={name}
                data-reveal
                className="grid grid-cols-[1rem_minmax(0,1fr)_auto] items-baseline gap-x-4 gap-y-1 py-3.5"
              >
                <span aria-hidden className={cn('size-4 self-center rounded-[5px]', color)} />
                <h3>{name}</h3>
                <strong className="text-xl tabular-nums">{percent}%</strong>
                <p className="col-span-2 col-start-2">{text}</p>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </LandingSection>
  );
}
