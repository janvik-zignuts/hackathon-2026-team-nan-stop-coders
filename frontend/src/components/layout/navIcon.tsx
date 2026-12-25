import type { ReactNode } from 'react';

// Lucide shapes (Building comes from the design artifact), drawn here so each part can move on its own.
// The class names are animated in `styles/navIcons.css`.
const SHAPES = {
  dashboard: (
    <>
      <rect className="ni-tile" width="7" height="9" x="3" y="3" rx="1" />
      <rect className="ni-tile ni-d1" width="7" height="5" x="14" y="3" rx="1" />
      <rect className="ni-tile ni-d2" width="7" height="9" x="14" y="12" rx="1" />
      <rect className="ni-tile ni-d3" width="7" height="5" x="3" y="16" rx="1" />
    </>
  ),
  building: (
    <>
      <rect x="4" y="3" width="16" height="18" rx="2" />
      <path className="ni-light" d="M9 8h.01" />
      <path className="ni-light ni-d1" d="M15 8h.01" />
      <path className="ni-light ni-d2" d="M9 12h.01" />
      <path className="ni-light ni-d3" d="M15 12h.01" />
      <path className="ni-draw ni-d4" pathLength={1} d="M10 21v-4h4v4" />
    </>
  ),
  users: (
    <>
      <g className="ni-hop">
        <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
        <circle cx="9" cy="7" r="4" />
      </g>
      <g className="ni-join">
        <path d="M16 3.128a4 4 0 0 1 0 7.744" />
        <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
      </g>
    </>
  ),
  house: (
    <g className="ni-settle">
      <path d="M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
      <path className="ni-draw ni-d2" pathLength={1} d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8" />
    </g>
  ),
  briefcase: (
    <>
      <path className="ni-handle" d="M16 20V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16" />
      <rect className="ni-case" width="20" height="14" x="2" y="6" rx="2" />
    </>
  ),
  chart: (
    <>
      <path d="M3 3v16a2 2 0 0 0 2 2h16" />
      <path className="ni-draw" pathLength={1} d="M8 17v-3" />
      <path className="ni-draw ni-d2" pathLength={1} d="M13 17V5" />
      <path className="ni-draw ni-d4" pathLength={1} d="M18 17V9" />
    </>
  ),
  userCog: (
    <>
      <g className="ni-nod">
        <circle cx="9" cy="7" r="4" />
      </g>
      <path d="M10 15H6a4 4 0 0 0-4 4v2" />
      <g className="ni-cog">
        <circle cx="18" cy="15" r="3" />
        <path d="m14.305 16.53.923-.382M15.228 13.852l-.923-.383M16.852 12.228l-.383-.923M16.852 17.772l-.383.924M19.148 12.228l.383-.923M19.53 18.696l-.382-.924M20.772 13.852l.924-.383M20.772 16.148l.924.383" />
      </g>
    </>
  ),
  settings: (
    <>
      <path
        className="ni-gear"
        d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915"
      />
      <circle className="ni-core" cx="12" cy="12" r="3" />
    </>
  ),
} satisfies Record<string, ReactNode>;

export type NavIconName = keyof typeof SHAPES;

/** Decorative icon beside a menu label. It animates when the `nav-link` around it is hovered or focused. */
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
