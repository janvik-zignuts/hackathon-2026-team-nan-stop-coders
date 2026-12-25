# Performance

Measure, change one thing, measure again. Do not optimize on suspicion.

Targets, at the 75th percentile of page loads: LCP 2.5 s or less, INP 200 ms or less, CLS 0.1 or less.

| Symptom | Look at | Usual fix |
|---|---|---|
| Slow first content (LCP) | Request waterfall, blocking awaits | Parallel fetching, Suspense, sized `next/image` |
| Slow response to input (INP) | React Profiler, long tasks | State closer to its use, fewer rows, `startTransition` |
| Layout jumps (CLS) | Images, fonts, late content | Set dimensions, matching skeletons, local fonts |
| Large bundle | `npx next analyze` | Smaller client boundary, lighter dependency, dynamic import |
| Too many requests | Network panel, query keys | Stable keys, `staleTime`, debounce |

## Rules

- Moving `"use client"` lower usually saves more than any memoization.
- Use `next/dynamic` for large optional parts such as charts, editors and maps. Not for small components or main content.
- Check a dependency's size before adding it, and import only what you use.
- Zod: `import * as z from "zod"`. Use `zod/mini` on size-sensitive public pages.
- Use `next/font/local`. `next/font/google` downloads at build time, so the build fails without network access.
- Give `next/image` a size, and `sizes` when it is responsive. Prioritise only the main image.
- Load third-party scripts with `next/script`, after interaction where possible.
- Use `<Link>` for navigation; it prefetches. Turn prefetch off only for long lists of heavy pages.
- If React Compiler is on, do not memoize by hand. If it is off, memoize only for a measured slow render or a value that needs a stable identity.
- Fix the cause of a render before hiding it with `memo`: often state held too high, or a new object passed to Context.
