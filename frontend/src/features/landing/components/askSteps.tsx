import { ChevronRightIcon } from 'lucide-react';

import { cn } from '@/lib/utils';

/** Pictures of the three steps. Decoration, so they have no text. */
const AsksArt = (
  <>
    <path
      className="fill-primary"
      d="M14 16h68a10 10 0 0 1 10 10v30a10 10 0 0 1-10 10H46L28 82V66H14A10 10 0 0 1 4 56V26a10 10 0 0 1 10-10z"
    />
    {[28, 48, 68].map((x, index) => (
      <circle
        key={x}
        className="fill-sun [transform-box:fill-box] motion-safe:animate-dot"
        style={{ animationDelay: `${index * -0.2}s` }}
        cx={x}
        cy={41}
        r={6}
      />
    ))}
  </>
);

const FollowsUpArt = (
  <>
    <circle
      className="origin-center fill-none stroke-coral [transform-box:fill-box] motion-safe:animate-sound-ring motion-reduce:hidden"
      cx={48}
      cy={38}
      r={30}
      strokeWidth={3}
    />
    <path className="fill-sun" d="M48 10a28 28 0 0 1 16 51v9H32v-9a28 28 0 0 1 16-51z" />
    <path
      className="stroke-sun-foreground"
      d="M40 40l8 8 8-8M48 48v18"
      fill="none"
      strokeWidth={4}
      strokeLinecap="round"
    />
    <rect className="fill-foreground" x={32} y={74} width={32} height={6} rx={3} />
    <rect className="fill-foreground" x={38} y={84} width={20} height={6} rx={3} />
  </>
);

const ScoresArt = (
  <>
    <circle className="fill-none stroke-border" cx={48} cy={48} r={36} strokeWidth={10} />
    <circle
      className="fill-none stroke-primary motion-safe:animate-ring-fill"
      cx={48}
      cy={48}
      r={36}
      strokeWidth={10}
      strokeLinecap="round"
      pathLength={100}
      strokeDasharray="83 100"
      transform="rotate(-90 48 48)"
    />
    <path
      className="stroke-primary"
      d="m34 49 10 10 19-21"
      fill="none"
      strokeWidth={8}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </>
);

const STEPS = [
  {
    title: 'Asks',
    text: 'Questions come from the job description and the resume.',
    art: AsksArt,
    tint: 'bg-secondary',
  },
  {
    title: 'Follows up',
    text: 'A second question, or a hint when a candidate is stuck.',
    art: FollowsUpArt,
    tint: 'bg-coral-soft',
  },
  {
    title: 'Scores with a reason',
    text: 'You read why, then you make the decision.',
    art: ScoresArt,
    tint: 'bg-sun-soft',
  },
];

/** What happens to every answer. The cards light up one after another, 2 seconds each. */
export function AskSteps() {
  return (
    <ol data-reveal className="grid gap-4 md:grid-cols-3 md:gap-8">
      {STEPS.map(({ title, text, art, tint }, index) => {
        // Negative: each card starts part of the way into the loop, so only one is lit from the first moment.
        const style = { animationDelay: `${index * 2 - 6}s` };
        return (
          <li key={title} className="relative flex">
            <div
              className="flex w-full items-center gap-4 rounded-xl border-2 border-transparent bg-background p-4 motion-safe:animate-step-glow md:flex-col md:p-6 md:text-center"
              style={style}
            >
              <span
                className={cn(
                  'relative flex size-20 shrink-0 items-center justify-center rounded-full md:size-28',
                  tint,
                )}
              >
                <svg
                  aria-hidden
                  viewBox="0 0 96 96"
                  className="size-14 overflow-visible motion-safe:animate-step md:size-18"
                  style={style}
                >
                  {art}
                </svg>
                <span
                  aria-hidden
                  className="absolute -top-1 -right-1 flex size-8 items-center justify-center rounded-full bg-primary font-extrabold text-primary-foreground"
                >
                  {index + 1}
                </span>
              </span>
              <div className="flex min-w-0 flex-1 flex-col gap-1">
                <h3 className="text-xl">{title}</h3>
                <p className="text-muted-foreground">{text}</p>
                {/* Fills while this card is lit. */}
                <span aria-hidden className="mt-2 h-1.5 overflow-hidden rounded-full bg-muted motion-reduce:hidden">
                  <span
                    className="block h-full origin-left rounded-full bg-primary motion-safe:animate-step-fill"
                    style={style}
                  />
                </span>
              </div>
            </div>
            {index < STEPS.length - 1 && (
              <ChevronRightIcon
                aria-hidden
                className="absolute top-1/2 -right-7 hidden size-6 -translate-y-1/2 text-primary motion-safe:animate-nudge md:block"
              />
            )}
          </li>
        );
      })}
    </ol>
  );
}
