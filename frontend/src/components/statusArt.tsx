import type { ReactNode } from 'react';

/** The round graphic of an empty or waiting state: an icon with the brand's accent dots. Decoration only. */
export function StatusArt({ icon, isPulsing = false }: { icon: ReactNode; isPulsing?: boolean }) {
  return (
    <div aria-hidden className="relative flex size-24 items-center justify-center">
      {isPulsing && (
        <span className="absolute inset-2 animate-ping rounded-full bg-primary/20 [animation-duration:2s] motion-reduce:hidden" />
      )}
      <span className="absolute inset-0 rounded-full bg-muted" />
      <span className="absolute top-1 -right-1 size-5 rounded-full bg-sun" />
      <span className="absolute bottom-2 -left-2 size-3 rounded-full bg-coral" />
      <span className="relative flex size-14 items-center justify-center rounded-full bg-card text-primary [&_svg]:size-7">
        {icon}
      </span>
    </div>
  );
}
