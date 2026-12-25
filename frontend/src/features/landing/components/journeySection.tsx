import { cn } from '@/lib/utils';

import { DecideArt, LinkArt, MatchArt, SetupArt, TalkArt, TestArt } from './journeyArt';
import { JourneyMotion } from './journeyMotion';
import { LandingSection, Lead, SectionTitle } from './landingSection';

const STEPS = [
  {
    name: 'Set up',
    title: 'Describe the job',
    text: 'Add your job description. AI drafts the skills, the test and the interview questions. You edit them, and nothing goes out before you approve it.',
    art: <SetupArt />,
    tint: 'bg-secondary',
  },
  {
    name: 'Share',
    title: 'Share one link to apply',
    text: 'Put the link or its QR code anywhere, for one job or several. Candidates apply from their browser with their resume.',
    art: <LinkArt />,
    tint: 'bg-sun-soft',
  },
  {
    name: 'Match',
    title: 'See how each resume fits',
    text: 'AI compares the resume with your skills, one by one, and says what is matched, unclear or missing.',
    art: <MatchArt />,
    tint: 'bg-coral-soft',
  },
  {
    name: 'Test',
    title: 'Test the skills online',
    text: 'Choice, written, case and code questions, with a clock and clear rules. You choose what the page checks for.',
    art: <TestArt />,
    tint: 'bg-secondary',
  },
  {
    name: 'Interview',
    title: 'Let the AI interviewers ask',
    text: 'They ask your questions and follow up on the answers, at a time that suits the candidate within the days you offer.',
    art: <TalkArt />,
    tint: 'bg-sun-soft',
  },
  {
    name: 'Decide',
    title: 'Read, rate and decide',
    text: 'You see a score with reasons and quotes. Teammates add their own ratings, and a person makes the decision.',
    art: <DecideArt />,
    tint: 'bg-coral-soft',
  },
];

/** Each card waits a little lower, so the edges of the earlier ones stay in view. */
const stickyTop = (index: number) => `${2 + index * 0.75}rem`;

/**
 * From application to decision. On wide screens the cards stick and pile up while the line beside them fills.
 * That is CSS `sticky`, not pinning: the page keeps scrolling normally. On phones and with reduced motion it is a list.
 */
export function JourneySection() {
  return (
    <LandingSection id="how" labelledBy="how-title" className="bg-muted">
      <JourneyMotion className="grid gap-8 lg:grid-cols-[16rem_minmax(0,1fr)] lg:gap-14 xl:grid-cols-[19rem_minmax(0,1fr)]">
        <div className="flex flex-col gap-4 self-start lg:sticky lg:top-10">
          <SectionTitle id="how-title">From application to decision</SectionTitle>
          <Lead>Six steps in one place. You are in charge of each one.</Lead>
          <StepRail />
        </div>
        {/* A flex column: in a grid, each card could only stick inside its own row. */}
        <ol className="flex flex-col gap-4 lg:gap-8">
          {STEPS.map(({ title, text, art, tint }, index) => (
            <li
              key={title}
              data-card
              style={{ top: stickyTop(index) }}
              className="[@media(min-height:44rem)]:lg:motion-safe:sticky"
            >
              <div
                className={cn(
                  'grid items-center gap-6 rounded-xl border-2 border-background p-5 sm:grid-cols-2 sm:gap-8 md:p-8 lg:min-h-104 xl:p-10',
                  tint,
                )}
              >
                <div className="flex flex-col items-start gap-3">
                  <span
                    aria-hidden
                    className="flex size-11 items-center justify-center rounded-full bg-primary text-lg font-extrabold text-primary-foreground"
                  >
                    {index + 1}
                  </span>
                  <h3 className="text-2xl">{title}</h3>
                  <p>{text}</p>
                </div>
                <div className="flex min-w-0 sm:justify-center">{art}</div>
              </div>
            </li>
          ))}
        </ol>
      </JourneyMotion>
    </LandingSection>
  );
}

/** The six steps in short, with a line that fills. Decoration: the cards say the same. */
function StepRail() {
  return (
    <div aria-hidden className="relative mt-4 hidden lg:block">
      <span className="absolute inset-y-4 left-3.5 w-1 rounded-full bg-border">
        <span data-line className="block h-full origin-top rounded-full bg-primary" />
      </span>
      <div className="relative flex flex-col gap-5">
        {STEPS.map(({ name }) => (
          <span key={name} className="flex items-center gap-4 font-bold">
            <span className="relative flex size-8 items-center justify-center rounded-full border-4 border-border bg-background">
              <span data-dot className="absolute -inset-1 flex items-center justify-center rounded-full bg-primary">
                <span className="size-2.5 rounded-full bg-sun" />
              </span>
            </span>
            {name}
          </span>
        ))}
      </div>
    </div>
  );
}
