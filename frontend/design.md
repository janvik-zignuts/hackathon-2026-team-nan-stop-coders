# Interview Platform — Global Design System

Version 1.0 · Implementation specification

## 1. Purpose and scope

Build a calm, editorial interview workspace: warm ivory, muted academic blue, wheat accents, restrained pastel feedback, crisp alignment and modest corners. This is a product UI, not a decorative landing page. Apply this specification to candidate and interviewer dashboards, scheduling, live interviews, questions, feedback, reports, settings and all empty/error/loading states.

Target WCAG 2.2 Level AA for complete pages and processes. This document is a design and engineering contract, not a certification. Validate actual rendered screens and flows with assistive technology and users. WCAG is normative; the WAI ARIA APG is informative. References at the end.

## 2. Design principles

- Quiet neutral surfaces; blue for primary actions; wheat for occasional emphasis. Do not use pastel text on white.
- Use typography, spacing and alignment for hierarchy; no default gradients, glow, glass, oversized pills or decorative shadows.
- Use semantic HTML first. Preserve browser zoom, text selection and familiar keyboard behavior.
- Keep status meaning consistent. Pair color with text and an icon; never color alone.
- All examples assume light mode. Do not enable a dark theme until separately tokenized and audited.

## 3. Typography

Use exactly two families: **Source Sans 3** for interface and **Newsreader** for editorial headings and interview questions. Self-host licensed WOFF2 variable fonts if possible; retain license notices. Load only needed subsets and weights, with font-display: swap. Fallbacks: system sans and Georgia. Test fallback layout and non-Latin scripts; add script-appropriate fallback fonts as needed (not extra brand fonts).

| Role | Family | Size / line height | Weight |
|---|---|---|---|
| Display | Newsreader | 3rem / 1.1 | 500 |
| Page title (h1) | Newsreader | 2.25rem / 1.2 | 500 |
| Section (h2) | Newsreader | 1.75rem / 1.25 | 500 |
| Subsection (h3) | Source Sans 3 | 1.375rem / 1.3 | 600 |
| Card title | Source Sans 3 | 1.125rem / 1.4 | 600 |
| Body | Source Sans 3 | 1rem / 1.5 | 400 |
| Label / button | Source Sans 3 | 0.9375rem / 1.4 | 600 |
| Supporting | Source Sans 3 | 0.875rem / 1.5 | 400 |
| Caption | Source Sans 3 | 0.8125rem / 1.5 | 400 |
| Interview question | Newsreader | 1.75rem / 1.35 | 500 |

Use sentence case, normal letter spacing and left alignment for prose. Use font-variant-numeric: tabular-nums for timers and scores. Keep reading lines around 45–75 characters where practical. Use one logical h1 per page and ordered heading levels; visual styles need not dictate semantic levels. Avoid fixed-height text containers, ellipsis for essential content, and tiny text for critical instructions. Allow user text spacing overrides and 200% text resize. Scale headings down modestly on small screens.

## 4. Color tokens and contrast

| Token | Hex | Purpose |
|---|---|---|
| primary | #365D91 | Primary actions, links |
| primary-hover | #294B78 | Hover/active |
| primary-soft | #DCE9F5 | Selected surfaces, info |
| wheat | #F4E3C5 | Warm accent surface |
| background | #F8F7F3 | App canvas |
| surface | #FFFFFF | Cards, fields |
| text | #24344D | Main text |
| text-muted | #526174 | Secondary text |
| border | #DDDCD6 | Decorative separators only |
| border-control | #8291A3 | Essential control edges on white; verify on other surfaces |
| success-bg / text | #E4EFE5 / #166534 | Completed, saved |
| warning-bg / text | #FBEDD5 / #92400E | Pending, attention |
| danger-bg / text | #F9E5E5 / #B91C1C | Failed, destructive |
| info-bg / text | #DCE9F5 / #365D91 | Informational |

### Contrast acceptance

WCAG 1.4.3: normal text >=4.5:1; large text >=3:1 (24 CSS px regular or 18.67 CSS px bold). 1.4.11: essential non-text indicators and boundaries >=3:1 against adjacent colors. AAA normal text >=7:1, large text >=4.5:1; AAA is not the project-wide target. Disabled controls have contrast exceptions but should remain legible. Decorative borders need not meet 3:1 if not needed to identify the component.

Calculated with WCAG sRGB relative luminance; rounded to two decimals, pass/fail uses unrounded values. Ratios are for these exact opaque pairs only.

| Foreground | Background | Ratio |
|---|---|---:|
| #FFFFFF | #365D91 | 6.71 |
| #FFFFFF | #294B78 | 8.85 |
| #24344D | #F4E3C5 | 9.94 |
| #24344D | #DCE9F5 | 10.17 |
| #526174 | #F8F7F3 | 5.90 |
| #526174 | #FFFFFF | 6.32 |
| #166534 | #E4EFE5 | 6.04 |
| #92400E | #FBEDD5 | 6.14 |
| #B91C1C | #F9E5E5 | 5.35 |
| #365D91 | #DCE9F5 | 5.43 |
| #8291A3 | #FFFFFF | 3.22 |

Never use white text on wheat or pastel surfaces. Do not use light status colors for text. Test all hover, focus, selected, error, disabled, overlay and translucent states in context; do not assume the token name guarantees contrast. Use a stronger border on tinted surfaces if needed. Links in prose are underlined. Color is not the only indicator of links, selection or errors.

## 5. CSS foundation

```css
:root {
  color-scheme: light;
  --font-ui: "Source Sans 3", system-ui, sans-serif;
  --font-editorial: "Newsreader", Georgia, serif;
  --color-primary: #365D91;
  --color-primary-hover: #294B78;
  --color-primary-soft: #DCE9F5;
  --color-on-primary: #FFFFFF;
  --color-wheat: #F4E3C5;
  --color-bg: #F8F7F3;
  --color-surface: #FFFFFF;
  --color-text: #24344D;
  --color-text-muted: #526174;
  --color-border: #DDDCD6;
  --color-border-control: #8291A3;
  --color-success-bg: #E4EFE5;
  --color-success-text: #166534;
  --color-warning-bg: #FBEDD5;
  --color-warning-text: #92400E;
  --color-danger-bg: #F9E5E5;
  --color-danger-text: #B91C1C;
  --color-info-bg: #DCE9F5;
  --color-info-text: #365D91;
  --color-focus: #365D91;
  --radius-input: 4px;
  --radius-button: 6px;
  --radius-card: 8px;
  --radius-dialog: 10px;
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-6: 1.5rem;
  --space-8: 2rem;
  --space-12: 3rem;
  --space-16: 4rem;
}
*, *::before, *::after { box-sizing: border-box; }
body {
  margin: 0;
  font-family: var(--font-ui);
  font-size: 1rem;
  line-height: 1.5;
  color: var(--color-text);
  background: var(--color-bg);
}
button, input, select, textarea { font: inherit; }
a { color: var(--color-primary); text-decoration: underline; }
:focus-visible {
  outline: 2px solid var(--color-focus);
  outline-offset: 3px;
}
h1, h2 { font-family: var(--font-editorial); font-weight: 500; }
h1 { font-size: 2.25rem; line-height: 1.2; }
h2 { font-size: 1.75rem; line-height: 1.25; }
h3 { font-size: 1.375rem; line-height: 1.3; font-weight: 600; }
.numeric { font-variant-numeric: tabular-nums; }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
@media (forced-colors: active) {
  :focus-visible { outline: 2px solid Highlight; }
  button, input, select, textarea { border: 1px solid ButtonText; }
}
```

Use focus rings with a contrasting separation/halo on dark or colored surfaces; test clipping and sticky headers. The sample is a starting point, not a complete component library. Use semantic tokens in components, not raw hex values. Map to the existing CSS tooling rather than introducing a new framework.

## 6. Layout and geometry

- Spacing: 4, 8, 12, 16, 24, 32, 48, 64px equivalent. Card padding 16–24px; section gaps 24–32px.
- Inputs 4px radius; buttons 6px; cards 8px; dialogs 10px; badges 4px. Avatars may be circular.
- 1px borders; shadows only for elevation (menus/dialogs), subtle and consistent.
- Mobile-first layout: single column by default; expand navigation and panels when content fits. Use fluid widths and max-widths; do not depend on device names.
- Desktop workspace: navigation, main content and optional contextual panel. On narrow screens collapse navigation and stack panels in logical reading order. Avoid CSS reordering that disagrees with keyboard order.
- Support 320 CSS px width and 400% zoom/reflow without loss or two-dimensional scrolling, except content genuinely requiring two dimensions (e.g. data tables). Keep table scrolling local and keyboard accessible.
- Use logical CSS properties for RTL readiness; test long names, translated strings and large text.

## 7. Component contracts

### Buttons and links
Primary: blue with white text; hover deep blue. Secondary: white with control border and ink text; wheat for occasional accent actions. Destructive: danger text or solid danger with white text (verify all states). Use native buttons for actions and anchors for navigation. Explicit type=button for non-submit actions. Icon-only buttons need accessible names and visible tooltips on hover AND focus. Avoid nested interactive elements. Aim for 44x44 CSS px targets; WCAG 2.5.8 AA minimum is 24x24 CSS px or qualifying spacing/exceptions. Do not rely on hover.

### Forms
Use visible labels linked to controls; placeholders are examples, not labels. Use native input types, autocomplete and inputmode where appropriate. Group related fields with fieldset/legend. Indicate required fields in text and programmatically. Provide concise instructions before input. On validation, retain entered values, identify errors in text, associate with aria-describedby and aria-invalid, and focus an error summary on failed submission when useful. Avoid validation on every keystroke. Provide correction suggestions. Handle server errors, duplicate submissions, pending state and retries; do not disable submit without explaining why.

### Navigation
Use header, nav, main and footer landmarks; label multiple navs. Provide skip-to-content link. Indicate current page with aria-current=page and a non-color cue. Use descriptive link names. On client-side navigation update document title and manage focus to main heading or equivalent. Mobile menu has an accessible name, expanded state, Escape dismissal and focus return.

### Dialogs and overlays
Prefer native dialog with showModal() or a tested accessible primitive. Provide accessible title, initial focus appropriate to content, contained tab order, Escape close where appropriate, visible close/cancel, inert background and focus restoration. For destructive confirmation focus the safe action first; name the item and consequence. Avoid nested dialogs. Tooltips are supplemental, dismissible, hoverable and persistent while needed; never hide essential instructions in them.

### Tabs, menus and disclosures
Use native details for simple disclosures where appropriate. For true tabs use tablist/tab/tabpanel, selected state, roving focus and arrow-key behavior per APG. Use menu semantics only for application menus with the full keyboard model; ordinary navigation is a list of links. Prefer native select for simple selection. Follow APG combobox pattern for searchable selection; test keyboard, empty results, loading and screen readers.

### Feedback and status
Success, warning, danger and info use semantic background/text pairs. Include icon plus text, not color alone. Use role=status or polite live regions for non-urgent asynchronous updates; reserve role=alert for urgent messages. Do not announce every keystroke or timer tick. Toasts must not be the sole location of critical information; provide persistent errors and a dismiss control. Loading skeletons are decorative and hidden from assistive tech; expose loading state with aria-busy and a concise status. Respect reduced motion.

### Tables and charts
Use semantic table, caption and scoped headers. Sort controls are buttons with aria-sort on the sorted header. Provide accessible names for row actions. Keep mobile tables scrollable or provide equivalent labeled cards; preserve all data. Charts need a text summary and accessible data table, distinct markers/labels and sufficient contrast; do not rely on color alone.

## 8. Interview-specific flows and edge cases

- **Before session:** explain duration, format, recording, data use and permissions before requesting camera/microphone access. Offer device selection, permission-denied guidance, retry and accessible alternatives where feasible. Never start recording silently.
- **Live session:** show question text, current step, recording/mute state and clearly labeled controls. Provide keyboard access, visible focus and accessible names. Support captions/transcripts for relevant audio/video; provide equivalent alternatives where required. Do not rely on audio cues alone.
- **Timing:** communicate limits in advance; offer adjustment, extension or untimed accommodation where applicable under WCAG 2.2.1. Explain exceptions if timing is essential. Warn before expiry, provide accessible extension controls when required, and avoid constant screen reader announcements. Pause where product rules permit.
- **Interruption:** handle network loss, device removal, permission revocation, reconnect, refresh, expired session and partial upload. Show persistent state, save progress where possible, prevent duplicate submissions, and explain whether recording is active. Never claim a save succeeded before confirmation.
- **Question and answer:** support long questions, multiline answers, keyboard input, copy/paste where permitted, IME composition and screen readers. Do not hijack browser shortcuts. Warn before leaving with unsaved work; provide save/retry and avoid data loss.
- **Completion:** confirm final submission when irreversible; show pending processing, success and failure separately. Provide a clear recovery path. Report generation may be delayed; avoid endless spinners.
- **Feedback and scores:** label score scale and meaning, show textual explanations, distinguish missing data from zero, and avoid implying certainty from automated evaluation. Provide accessible alternatives to charts. Protect sensitive interview content from accidental exposure.
- **Scheduling:** show timezone explicitly, handle DST, past dates, conflicts, rescheduling and cancellation. Use accessible date input or keyboard-operable picker with text entry.
- **Destructive actions:** identify affected records, confirm irreversible deletion, offer undo where possible, and handle partial failure.
- **Empty/error states:** distinguish no data, filtered-out data, offline, unauthorized and server failure. Offer a relevant next action; do not expose internal errors.
- **Privacy:** avoid sensitive content in URLs, notifications, logs and analytics; clearly communicate recording and retention controls. This is a product requirement, not a substitute for legal review.

## 9. Accessibility implementation requirements

- WCAG 2.2 AA: keyboard operation, no keyboard trap, logical focus order, visible focus, focus not entirely obscured, meaningful names/roles/states, status messages and error identification.
- Use native HTML first; ARIA adds semantics, not keyboard behavior. Never hide a focusable element with aria-hidden. Decorative icons use aria-hidden=true.
- Support 200% text resize, 320px reflow, text spacing overrides (line height 1.5, paragraph spacing 2em, letter spacing .12em, word spacing .16em) without clipping.
- Respect reduced motion and forced colors. Avoid flashing; meet WCAG flash thresholds. Provide pause/stop controls for applicable moving or auto-updating content.
- Support pointer cancellation, alternatives to dragging, and visible label text included in accessible names. Avoid motion-only interactions.
- Provide meaningful alt text for informative images, empty alt for decorative images, captions and audio descriptions or alternatives as required for media.
- Test authentication against WCAG 3.3.8: allow password managers and paste; provide accessible alternatives to cognitive tests. Avoid redundant entry within a process where required.
- Set document language and mark language changes. Use clear, concise language. Ensure all functionality works with keyboard, touch and assistive technology.
- Test target sizes, focus visibility, contrast, hover content and responsive behavior in actual component states. WCAG conformance applies to full pages and complete processes, not isolated tokens.

## 10. Suggested code organization

Adapt to the existing framework; do not create duplicate systems.

```text
src/
  styles/
    tokens.css        # semantic variables
    typography.css    # font faces and text styles
    globals.css       # reset, focus, accessibility utilities
  components/
    ui/               # button, input, dialog, alert, badge, table
    patterns/         # form field, empty state, page header
  tests/
    accessibility/    # component and journey checks
```

Component API should expose variants, sizes, disabled/loading states, accessible labels and native attributes. Prefer composition over page-specific overrides. Document states and examples in a component catalog. Keep one source of truth for tokens; review changes with contrast tests.

## 11. Verification and release checklist

- [ ] All semantic token pairings tested with unrounded contrast calculations.
- [ ] Every component has default, hover, focus, active, selected, disabled, loading and error states where applicable.
- [ ] Keyboard-only walkthrough of login, scheduling, interview, report and settings.
- [ ] Screen reader checks with NVDA + Firefox/Chrome and VoiceOver + Safari; test mobile with TalkBack/VoiceOver where supported.
- [ ] Automated axe-core or equivalent checks in component and end-to-end tests; investigate all findings. Automation does not establish conformance.
- [ ] Zoom 200% text and 400% page; 320px viewport, text spacing overrides, long content and localization.
- [ ] Reduced motion, forced colors, high contrast, touch target sizes, orientation and sticky overlays.
- [ ] Permission denial, offline/reconnect, expired session, time limits, unsaved changes and retry paths.
- [ ] Manual review with disabled users where possible; document issues, owners and remediation before release.

## 12. References

- [WCAG 2.2 normative standard](https://www.w3.org/TR/WCAG22/)
- [Understanding WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/)
- [ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/)
- [Keyboard interface practices](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/)
- [Modal dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)
- [Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html)
- [Source Sans 3](https://fonts.google.com/specimen/Source+Sans+3)
- [Newsreader](https://fonts.google.com/specimen/Newsreader)
