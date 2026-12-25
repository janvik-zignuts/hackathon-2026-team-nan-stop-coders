import { BotIcon, KeyboardIcon, LifeBuoyIcon, LinkIcon, RefreshCwIcon, ShieldCheckIcon } from 'lucide-react';

import { cn } from '@/lib/utils';

import { LandingSection, Lead, SectionTitle } from './landingSection';

const PROMISES = [
  {
    title: 'Told that it is AI',
    text: 'They read what is checked and how AI is used, and agree before a step starts.',
    Icon: BotIcon,
    tile: 'bg-secondary',
  },
  {
    title: 'Speak or type',
    text: 'They can answer the interviewer by voice or by text.',
    Icon: KeyboardIcon,
    tile: 'bg-coral-soft',
  },
  {
    title: 'No account',
    text: 'The personal link in their email opens their page in the browser.',
    Icon: LinkIcon,
    tile: 'bg-sun',
  },
  {
    title: 'Reconnect',
    text: 'After a lost connection, the interview goes on at the same question.',
    Icon: RefreshCwIcon,
    tile: 'bg-coral-soft',
  },
  {
    title: 'Ask for help',
    text: 'Extra time, fewer checks or an interview with a person: your team answers.',
    Icon: LifeBuoyIcon,
    tile: 'bg-sun',
  },
  {
    title: 'Their data, their choice',
    text: 'They can ask to have their personal data deleted at any time.',
    Icon: ShieldCheckIcon,
    tile: 'bg-secondary',
  },
];

export function CandidatesSection() {
  return (
    <LandingSection labelledBy="candidates-title">
      <div className="flex flex-col gap-8 rounded-xl bg-sun-soft px-4 py-8 md:gap-10 md:p-14">
        <div className="mx-auto flex max-w-160 flex-col gap-3 text-center">
          <SectionTitle id="candidates-title">Candidates know what to expect</SectionTitle>
          <Lead>A calm, clear interview from the first click to the last answer.</Lead>
        </div>
        <dl className="grid grid-cols-[repeat(auto-fit,minmax(min(300px,100%),1fr))] gap-4 md:gap-5">
          {PROMISES.map(({ title, text, Icon, tile }, index) => (
            <div key={title} data-reveal className="flex">
              <div className="group/promise flex w-full items-start gap-4 rounded-xl border-2 border-transparent bg-background p-5 transition-colors duration-300 hover:border-primary">
                <span
                  className={cn(
                    'flex size-14 shrink-0 items-center justify-center rounded-lg motion-safe:animate-float',
                    tile,
                  )}
                  style={{ animationDelay: `${index * -0.7}s` }}
                >
                  <Icon
                    aria-hidden
                    className="size-7 transition-transform duration-300 group-hover/promise:scale-125 motion-reduce:transition-none"
                  />
                </span>
                <div>
                  <dt className="text-xl font-extrabold">{title}</dt>
                  <dd className="text-muted-foreground">{text}</dd>
                </div>
              </div>
            </div>
          ))}
        </dl>
      </div>
    </LandingSection>
  );
}
