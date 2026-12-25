import { BotIcon, CaptionsIcon, CodeIcon, KeyboardIcon, LinkIcon, RefreshCwIcon } from 'lucide-react';

import { cn } from '@/lib/utils';

import { LandingSection, Lead, SectionTitle } from './landingSection';

const PROMISES = [
  {
    title: 'Told that it is AI',
    text: 'They see a clear notice and agree before anything starts.',
    Icon: BotIcon,
    tile: 'bg-secondary',
  },
  {
    title: 'Speak or type',
    text: 'If the microphone fails, they type and carry on.',
    Icon: KeyboardIcon,
    tile: 'bg-coral-soft',
  },
  { title: 'Read along', text: 'Captions show every question on screen.', Icon: CaptionsIcon, tile: 'bg-sun' },
  {
    title: 'Reconnect',
    text: 'If the page closes, they can return to the same interview.',
    Icon: RefreshCwIcon,
    tile: 'bg-coral-soft',
  },
  {
    title: 'Practise first',
    text: 'Developers can try the code editor before the real test.',
    Icon: CodeIcon,
    tile: 'bg-sun',
  },
  { title: 'No account', text: 'The invite link is all they need.', Icon: LinkIcon, tile: 'bg-secondary' },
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
