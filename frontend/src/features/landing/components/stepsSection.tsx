import { LandingSection, SectionTitle } from './landingSection';
import { ScoreRing } from './scoreRing';
import { InviteArt, ResumeArt, RoundsArt } from './stepArt';

const STEPS = [
  {
    art: <ResumeArt />,
    title: '1. Add job and resume',
    text: 'AI finds the skills you need and shows how well each candidate matches, and why.',
  },
  {
    art: <RoundsArt />,
    title: '2. Choose the rounds',
    text: 'Start from a ready template. Change the questions, the time and how much each round counts.',
  },
  {
    art: <InviteArt />,
    title: '3. Send the invite link',
    text: 'Candidates join from their browser. There is nothing to install and no account to make.',
  },
  {
    art: <ScoreRing score={83} className="size-29" />,
    title: '4. Read the report',
    text: 'See scores, reasons and quotes. Compare two or three candidates side by side.',
  },
];

export function StepsSection() {
  return (
    <LandingSection id="how" labelledBy="how-title">
      <div className="flex flex-col gap-8 md:gap-12">
        <SectionTitle id="how-title">From job description to report in four steps</SectionTitle>
        <ol className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4 lg:gap-10">
          {STEPS.map(({ art, title, text }) => (
            <li key={title} data-reveal className="flex flex-col gap-4">
              <div className="flex items-end sm:h-30">{art}</div>
              <h3>{title}</h3>
              <p>{text}</p>
            </li>
          ))}
        </ol>
      </div>
    </LandingSection>
  );
}
