# Demo data

Sample data for the organisation panel, used until its API is ready. The text comes from the design.

- Only a feature's `api/*Service.ts` imports from here, through `demoResponse` in `src/lib/demo`.
- Each file is typed with its feature's `types.ts`, so the screens never know the data is a sample.

To connect a feature: replace the `demoResponse(...)` calls in its service with real requests, adjust `types.ts` to the
API's answer, then delete its file here. When the last one is gone, delete this folder and `src/lib/demo`.
