# Campaign flow: initial note

- **Date:** 2026-12-25
- **Status:** implemented on `feat/api-campaign-flow`; not merged or deployed; static checks only, no API or test was run
- **Base path:** `<API_ORIGIN>/api/v1`
- **OpenAPI tags:** `campaigns`, `questions`, `candidates`, `applications`, `reviews`, `interview time`, `messages`, `candidate requests`, `public`, `candidate`, `candidate steps`, `candidate interview`. The exact fields are in `/docs`.
- **Rules behind it:** [campaign flow logic](../../backend/logic/campaign-flow.md)

## Pages the frontend must have

| Address | Purpose |
|---|---|
| `/j/<slug>` | Public apply page. The API returns the full address as `setup.public_url` |
| `/c#token=<token>` | Personal link from every email. Send the token to `POST /candidate/session`, then remove it from the address |

## Rules that are easy to miss

- **Candidate login:** the `verviq_candidate` cookie, for 7 days. A 401 on `/candidate/*` must not refresh the team login.
- **Setup saves:** send the last `setup.updated_at` as the exact string. A JavaScript `Date` drops the microseconds and causes a 409. Question changes return the new value as `campaign_updated_at`.
- **Long work:** `202` returns `job_id`. Poll `GET /background-jobs/{job_id}`, then load the record again.
- **Applying and resumes:** `multipart/form-data`, with a longer timeout than 15 seconds.
- **Answers:** keep one save at a time for each question. The last to arrive wins.
- **Interview:** heartbeat every 10 seconds. Reuse the same `request_id` when an answer is retried.
- **Clock:** use `server_now` and `deadline_at`, not the device clock.

## 409 answers with extra `data`

| `data` | Meaning |
|---|---|
| `missing: [{step, text}]` | Publishing is not possible yet |
| `needs_confirmation`, `unchecked_warnings`, `score_status` | Send the decision again with `confirm: true` |
| `version` | Someone else acted first; load the candidate again |
| `reason` | A candidate cannot start the step |
| `state` | The public campaign is not open |

## Access

New permission `candidates.review`, and two starter roles: `interviewer` (assigned campaigns only) and `viewer` (campaigns and counts, no candidates). An interviewer gets `marks_hidden: true` until their own ratings are submitted.

## Not included

Running code (`available` is always `false`), comparing candidates, links per college, and camera or phone pictures.
