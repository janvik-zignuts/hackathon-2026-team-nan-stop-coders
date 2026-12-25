# UI and accessibility

## Choosing components

How to design a reusable one is in `components.md`.

- Order of choice: an existing shared component, a shadcn component added with its CLI, a composition of both, then custom.
- Use shadcn/ui on Base UI. In an app that already uses Radix or another library, stay with it.
- Files in `components/ui/` stay generic: no data fetching or business words. Wrap them for product use.
- Before adding a component from a public registry, check its licence, dependencies and accessibility.

## Tokens

- Colours, radius and fonts are CSS variables in `globals.css`, exposed to Tailwind with `@theme`.
- Use names that state purpose: `background`, `foreground`, `primary`, `muted`, `destructive`, `border`.
- No hex, `rgb()` or palette classes such as `bg-blue-500` in feature code. Dark mode then works without edits.
- Keep to the Tailwind spacing and type scales. Avoid arbitrary values such as `mt-[13px]`.
- Start with the small-screen layout and add breakpoints upward.

## Every data view

| State | Show |
|---|---|
| Loading | Skeleton the same size as the content |
| Empty, no data yet | What this is and the action to add the first one |
| Empty, filters match nothing | Say so, with a reset button |
| Error | What failed and a retry button |
| Success | The content; keep it visible while refreshing |

Test with long names, one item, many items, and a 320 px wide screen.

## Dialogs, tables, feedback

- Use the shared dialog. It handles focus, Escape and scroll. Use an alert dialog for destructive confirmation.
- Put a dialog in the URL only when it should open from a link.
- Use a real `<table>` for tabular data. Add TanStack Table for column control, and virtualization when hundreds of rows show at once.
- Use a toast for a finished background action. Put errors that need a fix next to their cause.

## Accessibility: WCAG 2.2 AA

- Use native elements: `button` for actions, `a` for navigation, one `h1`, headings in order.
- Every control has a visible label. Icon-only buttons need an accessible name.
- Everything works by keyboard, in a sensible order, with visible focus.
- Text contrast is at least 4.5:1, or 3:1 for large text. Control borders and states need 3:1.
- Content works at 320 CSS pixels wide without scrolling both ways. Data tables and maps are exempt.
- Do not rely on colour alone for status.
- Tie errors to fields with `aria-describedby`. Announce async results with `role="status"` or `role="alert"`.
- Respect `prefers-reduced-motion`.
- Prefer removing ARIA to adding it when a native element does the job.
