import { ChartColumnIcon, CodeXmlIcon, MessagesSquareIcon, PuzzleIcon, UsersIcon } from 'lucide-react';

import { cn } from '@/lib/utils';

/** The cards that circle the page. */
const CARDS = [
  { icon: CodeXmlIcon, chip: 'bg-primary text-primary-foreground', bar: 'w-8 bg-primary' },
  { icon: MessagesSquareIcon, chip: 'bg-sun text-sun-foreground', bar: 'w-6 bg-sun' },
  { icon: PuzzleIcon, chip: 'bg-coral text-foreground', bar: 'w-9 bg-coral' },
  { icon: ChartColumnIcon, chip: 'bg-secondary text-primary', bar: 'w-5 bg-primary' },
  { icon: UsersIcon, chip: 'bg-sun-soft text-sun-foreground', bar: 'w-7 bg-sun' },
];
/** Seconds of one round. The same as `--animate-orbit`. */
const ORBIT_S = 16;

const LINES = ['w-16', 'w-12', 'w-18', 'w-10', 'w-16', 'w-14'];

/** Pieces of the text that leave the page, each in its own direction. */
const PIECES = [
  'top-5 left-4 w-8 bg-sun [--lift-x:-70px] [--lift-y:-46px]',
  'top-11 left-10 w-6 bg-coral [--lift-x:80px] [--lift-y:-30px] motion-safe:[animation-delay:0.8s]',
  'top-18 left-4 w-7 bg-primary [--lift-x:-84px] [--lift-y:-8px] motion-safe:[animation-delay:1.6s]',
  'top-8 left-9 w-8 bg-sun [--lift-x:62px] [--lift-y:-58px] motion-safe:[animation-delay:2.4s]',
];

/**
 * The picture while AI prepares something: it reads a page, and cards circle around it in 3D. Decoration only, so the
 * text beside it says what happens. Still when `isMoving` is false and with reduced motion.
 */
export function AiWorkingArt({ isMoving = true }: { isMoving?: boolean }) {
  return (
    <div
      aria-hidden
      className={cn(
        'relative h-60 w-full max-w-sm perspective-[900px] max-sm:-my-6 max-sm:scale-75',
        !isMoving && '**:[animation-play-state:paused]!',
      )}
    >
      {/* The middle of the scene, seen a little from above. Everything is placed around this point. */}
      <div className="absolute top-[42%] left-1/2 size-0 rotate-x-[-14deg] transform-3d">
        <div className="absolute -top-20 -left-37.5 size-75 rotate-x-90 rounded-full bg-muted">
          <div className="absolute inset-4.5 rounded-full border-2 border-dashed border-primary/30 motion-safe:animate-spin motion-safe:[animation-duration:32s]" />
          <div className="absolute inset-24 rounded-full bg-primary/15" />
        </div>

        <div className="absolute -top-21 -left-13 h-32 w-26 transform-[rotateY(-16deg)] transform-3d motion-safe:animate-page-sway">
          <div className="absolute inset-0 translate-z-[-8px] rounded-md bg-primary" />
          <div className="absolute inset-0 space-y-2.5 rounded-md border-3 border-primary bg-background px-3 py-4">
            {LINES.map((width, index) => (
              <div key={index} className={cn('h-1.5 rounded-full bg-border', width)} />
            ))}
          </div>
          <div className="absolute inset-x-[-8px] top-2.5 translate-z-[12px]">
            <div className="h-1.5 rounded-full bg-coral [--scan-distance:100px] motion-safe:animate-scan" />
          </div>
          {PIECES.map((piece) => (
            <div
              key={piece}
              className={cn('absolute h-1.5 rounded-full motion-safe:animate-lift-off motion-reduce:hidden', piece)}
            />
          ))}
        </div>

        {CARDS.map(({ icon: Icon, chip, bar }, index) => {
          // Half a step further, so that no card stands right in front of the page when nothing moves.
          const share = (index + 0.5) / CARDS.length;
          const angle = share * 360;
          return (
            <div
              key={index}
              className="absolute -top-6.5 -left-7.5 flex h-18 w-15 flex-col items-center justify-center gap-2 rounded-md border bg-card shadow-sm [--orbit:132px] motion-safe:animate-orbit"
              style={{
                transform: `rotateY(${angle}deg) translateZ(var(--orbit)) rotateY(${-angle}deg)`,
                animationDelay: `${-share * ORBIT_S}s`,
              }}
            >
              <span className={cn('flex size-8 items-center justify-center rounded-sm', chip)}>
                <Icon className="size-4.5" />
              </span>
              <span className={cn('h-1.5 rounded-full', bar)} />
            </div>
          );
        })}
      </div>
    </div>
  );
}
