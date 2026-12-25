import type { HTMLAttributes, ReactNode, SyntheticEvent } from 'react';

// Lucide shapes (Building comes from the design artifact), drawn here so each part can move on its own.
// The class names are animated in `styles/navIcons.css`.
const SHAPES = {
  dashboard: (
    <>
      <rect className="ni-shrink" width="7" height="9" x="3" y="3" rx="1" />
      <rect className="ni-grow" width="7" height="5" x="14" y="3" rx="1" />
      <rect className="ni-sink" width="7" height="9" x="14" y="12" rx="1" />
      <rect className="ni-rise" width="7" height="5" x="3" y="16" rx="1" />
    </>
  ),
  building: (
    <>
      <rect x="4" y="3" width="16" height="18" rx="2" />
      <path className="ni-light ni-d2" d="M9 8h.01" />
      <path className="ni-light ni-d2" d="M15 8h.01" />
      <path className="ni-light" d="M9 12h.01" />
      <path className="ni-light" d="M15 12h.01" />
      <path className="ni-door ni-d4" d="M10 21v-4h4v4" />
    </>
  ),
  users: (
    <>
      <g className="ni-bow">
        <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
        <circle cx="9" cy="7" r="4" />
      </g>
      <g className="ni-bow-back ni-d4">
        <path d="M16 3.128a4 4 0 0 1 0 7.744" />
        <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
      </g>
    </>
  ),
  house: (
    <>
      <path d="M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
      <path className="ni-door" d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8" />
    </>
  ),
  briefcase: (
    <g className="ni-carry">
      <path d="M16 20V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16" />
      <rect width="20" height="14" x="2" y="6" rx="2" />
    </g>
  ),
  layers: (
    <>
      <path
        className="ni-lift"
        d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z"
      />
      <path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12" />
      <path className="ni-drop" d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17" />
    </>
  ),
  message: (
    <>
      <path d="M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719" />
      <path className="ni-dot" d="M8 12h.01" />
      <path className="ni-dot ni-d2" d="M12 12h.01" />
      <path className="ni-dot ni-d4" d="M16 12h.01" />
    </>
  ),
  scale: (
    <>
      <path d="M12 3v18M7 21h10" />
      <path className="ni-beam" d="M3 7h1a17 17 0 0 0 8-2 17 17 0 0 0 8 2h1" />
      <path className="ni-pan-left" d="m5 8 3 8a5 5 0 0 1-6 0zV7" />
      <path className="ni-pan-right" d="m19 8 3 8a5 5 0 0 1-6 0zV7" />
    </>
  ),
} satisfies Record<string, ReactNode>;

export type NavIconName = keyof typeof SHAPES;

const play = ({ currentTarget }: SyntheticEvent<HTMLElement>) => {
  currentTarget.dataset.playing = '';
};

/** Spread on the `nav-link` around a `NavIcon`. Its animation then runs to the end even if the pointer leaves. */
export const navLinkMotion: HTMLAttributes<HTMLElement> = {
  onPointerEnter: play,
  onFocus: (event) => {
    if (event.currentTarget.matches(':focus-visible')) play(event);
  },
  onAnimationEnd: ({ currentTarget }) => {
    const isRunning = currentTarget.getAnimations({ subtree: true }).some(({ playState }) => playState === 'running');
    if (!isRunning) delete currentTarget.dataset.playing;
  },
};

/** Decorative icon beside a menu label. It animates with the `navLinkMotion` link around it. */
export function NavIcon({ name }: { name: NavIconName }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="nav-icon size-5 shrink-0 overflow-visible"
    >
      {SHAPES[name]}
    </svg>
  );
}
