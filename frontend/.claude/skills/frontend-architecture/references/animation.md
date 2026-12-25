# Animation: GSAP and Lenis

Motion explains something: what changed, what belongs together, where to look. If it does not, leave it out. `design.md` sets the limits: how long, how much, and what may loop.

Contents: choose the tool · GSAP in React · scroll animation · SVG · Lenis · reduced motion and access · check

## Choose the tool

| Need | Use | Why |
|---|---|---|
| Hover, focus, press, open and close | CSS transition | No JavaScript, never late |
| Entrance of content visible on page load | CSS keyframes with `backwards` | Starts with the first paint. GSAP starts after hydration, so the content would show, vanish and return |
| Loop with a pause button | CSS keyframes and `animation-play-state` | One property pauses it |
| Reveal on scroll, scrubbing, sequences, staggering | GSAP and ScrollTrigger | CSS support is uneven, and timing gets hard to maintain |
| Smooth wheel scrolling | Lenis | One instance for the app |

Do not add a second animation library.

## GSAP in React

Packages: `gsap` and `@gsap/react`. All plugins are in the `gsap` package.

- Register plugins once, in the feature's `motion.ts`, and import `gsap` from there.
- Animate inside `useGSAP`, never in a plain `useEffect`. It cleans up tweens and ScrollTriggers on unmount, and in Strict Mode's double run.
- Pass `scope` when you use selector text, so it matches only inside that component.
- When the animation follows state, pass `dependencies` and `revertOnUpdate: true`.
- Wrap event handlers that create tweens in `contextSafe`. Otherwise they are not cleaned up.
- Do not animate a property that React also sets through `style` or `className`.
- Elements swapped by state need a `key`. Without it React reuses the node, with the old inline transform still on it.
- Import GSAP only in the client components that animate, so other pages do not download it.

```tsx
'use client';

export function QuestionCard({ question }: { question: string }) {
  const text = useRef<HTMLParagraphElement>(null);

  useGSAP(
    () => {
      gsap.matchMedia().add('(prefers-reduced-motion: no-preference)', () => {
        gsap.from(text.current, { opacity: 0, y: 14, duration: 0.45, ease: 'power3.out' });
      });
    },
    { dependencies: [question], revertOnUpdate: true },
  );

  return <p ref={text}>{question}</p>;
}
```

### Keep sections on the server

One small client component wraps the page and animates what the markup asks for with data attributes. The sections stay Server Components. Example: `src/features/landing/components/landingMotion.tsx` with `data-reveal`, `data-motion` and `data-parallax`.

## Scroll animation

- Animate `transform` and `opacity` only. Width, height, top and margin force layout on every frame.
- Hide elements for a reveal with `opacity`, not `autoAlpha`. `autoAlpha` sets `visibility: hidden`, so the Tab key skips links that have not appeared yet.
- Hide only what is below the screen. Hiding content that is already visible makes it blink.
- Use `once: true` for reveals. Content that keeps hiding again is hard to read.
- Use `ScrollTrigger.batch` for lists, so elements that arrive together are staggered.
- Remove leftover inline styles with `clearProps`.
- With `scrub`, use `ease: 'none'`.
- Refresh ScrollTrigger when the page height changes after load, such as an opened disclosure. A `ResizeObserver` that calls `ScrollTrigger.refresh(true)` covers every case.
- Avoid pinning. It traps the reader, and it is fragile on phones.

## SVG

- Rotate and scale with `transformOrigin: '50% 50%'`. GSAP measures it from the shape itself.
- Draw a line: `pathLength={100}` and `strokeDasharray={100}`, then animate `attr: { 'stroke-dashoffset': 100 }` with `from`.
- Animate SVG attributes through `attr: {}`.
- An animated picture must be inline. A file in `<img>` cannot be reached from the page.
- Colours come from tokens, such as `className="fill-primary"`.

## Lenis

Mounted once, in `src/providers/smoothScroll.tsx`, as `<ReactLenis root />` without children.

| Option | Why |
|---|---|
| `anchors: true` | `<a href="#plans">` scrolls smoothly. It respects `scroll-margin-top` |
| `allowNestedScroll: true` | Menus, dialogs and tables keep their own scrolling |
| `stopInertiaOnNavigate: true` | A new route is not moved by the old page's momentum |
| `virtualScroll` returning `false` while the page is locked | Base UI locks `body`, which Lenis does not notice, so the page would move behind a dialog |

- Do not create another instance, and do not add `scroll-behavior: smooth`. Two systems fight over the position.
- Leave touch scrolling native: no `syncTouch`.
- Scroll from code with `useLenis()` and `lenis.scrollTo(target)`.
- An area that still scrolls wrongly gets `data-lenis-prevent`.
- On a page with ScrollTrigger, keep the two in step: `useLenis(() => ScrollTrigger.update(), [])`.
- Lenis needs `lenis/dist/lenis.css`. Import it beside the provider.

## Reduced motion and access

- GSAP ignores the system setting, so put every animation in `gsap.matchMedia()` with `(prefers-reduced-motion: no-preference)`. In CSS use `motion-safe:`.
- Lenis 1.3.32 respects the setting by itself (`respectReducedMotion`, on by default). Check this when you change its version.
- The page must be complete with no animation at all: with JavaScript off, and with reduced motion.
- Anything that moves for more than 5 seconds needs a pause button.
- When a number counts up, give the final value in an `aria-label`.
- No flashing. Never delay reading or a click until an animation ends.

## Check

1. Reduced motion on: everything is visible and still.
2. Reload halfway down the page: nothing stays hidden.
3. Tab through the page from the top: focus never lands on something invisible.
4. Open a dialog and a long select: the page behind stays put, and the list scrolls.
5. Follow a link while the page is still moving: the new page starts at the top.
6. Leave the page and come back: animations run once, not twice.
