import {
  CrownIcon,
  EyeIcon,
  EyeOffIcon,
  HistoryIcon,
  ScaleIcon,
  StarIcon,
  Trash2Icon,
  TriangleAlertIcon,
  UserSearchIcon,
} from 'lucide-react';

import { cn } from '@/lib/utils';

import { LandingSection, Lead, SectionTitle } from './landingSection';

const ROLES = [
  { name: 'Organisation admin', text: 'Does everything, and invites the team', Icon: CrownIcon, tile: 'bg-sun' },
  {
    name: 'Recruiter',
    text: 'Runs hiring from the first job to the decision',
    Icon: UserSearchIcon,
    tile: 'bg-secondary',
  },
  {
    name: 'Interviewer',
    text: 'Rates candidates of the openings they are given',
    Icon: StarIcon,
    tile: 'bg-coral-soft',
  },
  { name: 'Viewer', text: 'Sees openings and progress, without candidate details', Icon: EyeIcon, tile: 'bg-muted' },
];

const RULES = [
  {
    title: 'People rate first',
    text: 'An interviewer sees the AI scores only after giving their own ratings.',
    Icon: StarIcon,
    tone: 'bg-sun-soft',
  },
  {
    title: 'Skills, not names',
    text: 'Name and contact details are taken out before AI compares a resume with your skills.',
    Icon: EyeOffIcon,
    tone: 'bg-secondary',
  },
  {
    title: 'Never part of a score',
    text: 'Accent, appearance, age, gender, religion, caste and disability do not count.',
    Icon: ScaleIcon,
    tone: 'bg-coral-soft',
  },
  {
    title: 'A warning is not a verdict',
    text: 'Leaving the screen is noted for a person to check. It never changes a mark.',
    Icon: TriangleAlertIcon,
    tone: 'bg-coral-soft',
  },
  {
    title: 'A clear history',
    text: 'See what happened to each candidate, with the reason for each decision.',
    Icon: HistoryIcon,
    tone: 'bg-sun-soft',
  },
  {
    title: 'Data that can go',
    text: 'When a candidate asks, your team removes their personal data for good.',
    Icon: Trash2Icon,
    tone: 'bg-secondary',
  },
];

export function ControlSection() {
  return (
    <LandingSection id="control" labelledBy="control-title">
      <div className="flex flex-col gap-8 md:gap-12">
        <div className="flex max-w-180 flex-col gap-3">
          <SectionTitle id="control-title">Fair for candidates, controlled by your team</SectionTitle>
          <Lead>AI does the asking and the first marking. People keep the keys.</Lead>
        </div>
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.7fr)] lg:gap-5">
          <div data-reveal className="flex flex-col gap-5 rounded-xl bg-primary p-5 text-primary-foreground md:p-7">
            <div className="flex flex-col gap-2">
              <h3>Everyone sees only what they need</h3>
              <p>Start with four roles, or make your own and choose what each one may do.</p>
            </div>
            <ul className="flex flex-1 flex-col justify-between gap-3">
              {ROLES.map(({ name, text, Icon, tile }) => (
                <li key={name} className="flex items-center gap-3.5 rounded-lg bg-background p-3.5 text-foreground">
                  <span
                    data-motion="pop"
                    className={cn('flex size-11 shrink-0 items-center justify-center rounded-full', tile)}
                  >
                    <Icon aria-hidden className="size-5" />
                  </span>
                  <span className="min-w-0">
                    <strong className="block leading-tight">{name}</strong>
                    <span className="text-sm text-muted-foreground">{text}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>
          <ul className="grid gap-4 sm:grid-cols-2 lg:gap-5">
            {RULES.map(({ title, text, Icon, tone }) => (
              <li key={title} data-reveal className={cn('flex flex-col gap-2 rounded-xl p-5 md:p-6', tone)}>
                <Icon aria-hidden className="mb-1 size-8 text-primary" />
                <h3 className="text-lg">{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </LandingSection>
  );
}
