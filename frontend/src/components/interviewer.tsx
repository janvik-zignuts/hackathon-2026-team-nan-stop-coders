import type { ReactNode } from 'react';

export type InterviewerId = 'anaya' | 'kabir' | 'ritu';

const EYES = (
  <g className="fill-foreground">
    <circle cx={52} cy={58} r={2.6} />
    <circle cx={68} cy={58} r={2.6} />
  </g>
);

type MouthProps = {
  isSpeaking: boolean;
  light?: boolean;
  /** Takes turns in a 9 second loop, starting at this many seconds into it (zero or less). */
  turnDelay?: number;
};

function Mouth({ isSpeaking, light = false, turnDelay }: MouthProps) {
  if (turnDelay !== undefined) {
    const style = { animationDelay: `${turnDelay}s` };
    return (
      <>
        {/* Without motion only the smile shows. */}
        <g className="motion-safe:animate-turn-quiet" style={style}>
          <Mouth isSpeaking={false} light={light} />
        </g>
        <g className="opacity-0 motion-safe:animate-turn-speak" style={style}>
          <Mouth isSpeaking light={light} />
        </g>
      </>
    );
  }
  if (isSpeaking)
    return (
      <ellipse
        cx={60}
        cy={71}
        rx={6}
        ry={light ? 4 : 5}
        className={`origin-center [transform-box:fill-box] motion-safe:animate-mouth ${light ? 'fill-(--art-mouth-light)' : 'fill-(--art-mouth)'}`}
      />
    );
  return (
    <path
      d={light ? 'M54 71q6 4 12 0' : 'M53 69q7 6 14 0'}
      fill="none"
      strokeWidth={2.6}
      strokeLinecap="round"
      className={light ? 'stroke-(--art-mouth-light)' : 'stroke-(--art-mouth)'}
    />
  );
}

const PEOPLE: Record<InterviewerId, (mouth: Omit<Parameters<typeof Mouth>[0], 'light'>) => ReactNode> = {
  anaya: (mouth) => (
    <>
      <path className="fill-(--art-anaya-hair)" d="M31 66c0-26 10-42 29-42s29 16 29 42v24q-29 10-58 0z" />
      <path className="fill-(--art-anaya-top)" d="M14 124c2-24 18-33 46-33s44 9 46 33z" />
      <rect className="fill-(--art-anaya-neck)" x={51} y={74} width={18} height={24} rx={9} />
      <ellipse className="fill-(--art-anaya-skin)" cx={60} cy={58} rx={21} ry={24} />
      <path
        className="fill-(--art-anaya-hair)"
        d="M37 56c0-18 10-28 24-28 13 0 21 10 21 26-12-1-20-6-25-14-4 9-11 14-20 16z"
      />
      {EYES}
      <Mouth {...mouth} />
      <circle className="fill-sun" cx={39} cy={68} r={3} />
      <circle className="fill-sun" cx={81} cy={68} r={3} />
    </>
  ),
  kabir: (mouth) => (
    <>
      <path className="fill-coral" d="M14 124c2-24 18-33 46-33s44 9 46 33z" />
      <rect className="fill-(--art-kabir-neck)" x={51} y={74} width={18} height={24} rx={9} />
      <ellipse className="fill-(--art-kabir-skin)" cx={60} cy={58} rx={21} ry={24} />
      <path className="fill-(--art-kabir-hair)" d="M38 62c1 16 9 22 22 22s21-6 22-22c-4 6-8 5-22 5s-18 1-22-5z" />
      <path
        className="fill-(--art-kabir-hair)"
        d="M37 54c-2-18 9-28 24-28 16 0 24 10 22 28-3-8-6-12-12-12-8 0-10 2-18 1-8-1-13 3-16 11z"
      />
      {EYES}
      <g fill="none" strokeWidth={2.4} className="stroke-foreground">
        <circle cx={51} cy={58} r={7.5} />
        <circle cx={69} cy={58} r={7.5} />
        <path d="M58.500 57h3" />
      </g>
      <g transform="translate(0 2)">
        <Mouth {...mouth} light />
      </g>
    </>
  ),
  ritu: (mouth) => (
    <>
      <circle className="fill-(--art-ritu-hair)" cx={60} cy={22} r={11} />
      <path className="fill-foreground" d="M14 124c2-24 18-33 46-33s44 9 46 33z" />
      <path className="fill-background" d="M47 92h26l-13 26z" />
      <rect className="fill-(--art-ritu-neck)" x={51} y={74} width={18} height={24} rx={9} />
      <ellipse className="fill-(--art-ritu-skin)" cx={60} cy={58} rx={21} ry={24} />
      <path className="fill-(--art-ritu-hair)" d="M37 60c-2-20 8-32 23-32s25 12 23 32c-3-12-9-19-23-19s-20 7-23 19z" />
      {EYES}
      <Mouth {...mouth} />
    </>
  ),
};

/** One AI interviewer, drawn in a 120 by 124 space. Put it inside an `<svg>`. */
export function Interviewer({
  id,
  isSpeaking = false,
  turnDelay,
}: {
  id: InterviewerId;
  isSpeaking?: boolean;
  turnDelay?: number;
}) {
  return PEOPLE[id]({ isSpeaking, turnDelay });
}
