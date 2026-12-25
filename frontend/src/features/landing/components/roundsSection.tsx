import { CodeIcon, MicIcon, UsersIcon } from 'lucide-react';

import { cn } from '@/lib/utils';

import { LandingSection, Lead, SectionTitle } from './landingSection';

/** `start` is where the arc of the round begins on the wheel, out of 100. */
const ROUNDS = [
  {
    name: 'Interview',
    percent: 50,
    start: 0,
    minutes: 30,
    Icon: MicIcon,
    stroke: 'stroke-primary',
    tile: 'bg-primary text-primary-foreground',
    text: 'Three interviewers, by voice, with captions on screen.',
  },
  {
    name: 'Practical task',
    percent: 30,
    start: 50,
    minutes: 15,
    Icon: CodeIcon,
    stroke: 'stroke-sun',
    tile: 'bg-sun text-sun-foreground',
    text: 'A written task, case study or code for the field.',
  },
  {
    name: 'Group discussion',
    percent: 20,
    start: 80,
    minutes: 15,
    Icon: UsersIcon,
    stroke: 'stroke-coral',
    tile: 'bg-coral text-foreground',
    text: 'Three to six people, with an AI host who gives turns and keeps time.',
  },
];

/** Each round is lit for 2 of 6 seconds. Negative, so that only one is lit from the first moment. */
const turnStyle = (index: number) => ({ animationDelay: `${index * 2 - 6}s` });

export function RoundsSection() {
  return (
    <LandingSection labelledBy="rounds-title">
      <div className="flex flex-col gap-10">
        <div className="mx-auto flex max-w-180 flex-col gap-3 text-center">
          <SectionTitle id="rounds-title">More than one conversation</SectionTitle>
          <Lead>
            Use one round or all three. You choose how much each one counts, and every candidate for the job is scored
            on the same points.
          </Lead>
        </div>
        <div className="grid items-center gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] lg:gap-16">
          <figure data-reveal className="flex flex-col items-center gap-4">
            {/* Decoration: the cards say the same in words. The lit arc matches the lit card. */}
            <svg aria-hidden viewBox="0 0 200 200" className="w-full max-w-90">
              <circle className="fill-muted" cx={100} cy={100} r={52} />
              {ROUNDS.map(({ name, percent, start, stroke }, index) => (
                <circle
                  key={name}
                  className={cn('fill-none motion-safe:animate-arc-lift', stroke)}
                  style={turnStyle(index)}
                  cx={100}
                  cy={100}
                  r={74}
                  strokeWidth={26}
                  pathLength={100}
                  strokeDasharray={`${percent - 0.8} 100`}
                  strokeDashoffset={-start}
                  transform="rotate(-90 100 100)"
                />
              ))}
              <text x={100} y={104} textAnchor="middle" fontSize={38} className="fill-foreground font-extrabold">
                60
              </text>
              <text x={100} y={124} textAnchor="middle" fontSize={14} className="fill-muted-foreground">
                minutes
              </text>
            </svg>
            <figcaption className="text-muted-foreground">Example: Backend developer</figcaption>
          </figure>
          <ul className="flex flex-col gap-4">
            {ROUNDS.map(({ name, percent, minutes, Icon, tile, text }, index) => (
              <li key={name} data-reveal>
                <div
                  className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 rounded-xl border-2 border-transparent bg-muted p-4 motion-safe:animate-step-glow md:p-5"
                  style={turnStyle(index)}
                >
                  <span className={cn('flex size-14 items-center justify-center rounded-lg md:row-span-2', tile)}>
                    <Icon aria-hidden className="size-7 motion-safe:animate-step" style={turnStyle(index)} />
                  </span>
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <h3>{name}</h3>
                    <span className="rounded-full bg-background px-3 py-0.5 text-sm font-bold">{minutes} min</span>
                  </div>
                  <p className="text-end leading-none">
                    <strong className="text-3xl font-extrabold tabular-nums">{percent}%</strong>
                    <span className="block text-sm text-muted-foreground">of score</span>
                  </p>
                  <p className="col-span-3 md:col-span-2 md:col-start-2">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </LandingSection>
  );
}
