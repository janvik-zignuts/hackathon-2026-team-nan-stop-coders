# Dashboard and campaign analytics

- **Date:** 2026-12-25
- **Status:** written on `feat/api-billing-admin-analytics`; not merged or deployed; endpoints called on a local server on 2026-12-25, without campaign results
- **Base path:** `/api/v1`. Both need `dashboard.read`

Both accept `from`, `to` (days when people applied, in the organisation's timezone) and `job_id`. 400 when `from` is after `to`.

## `GET /analytics/dashboard`

| Field | Meaning |
|---|---|
| `has_campaigns` | False: show "Create your first job", not a page of zeros |
| `open_jobs`, `open_campaigns`, `draft_campaigns` | Not changed by the filters |
| `candidates`, `on_hold`, `stages` | Applications, and where they are now |
| `recent_interviews` | The newest 5 |
| `actions` | The first 5 things to do and `total`. `GET /home/actions` has more |
| `credits_left` | Null for people who cannot see all candidates |

## `GET /analytics/campaigns/{campaign_id}`

| Field | Meaning |
|---|---|
| `has_candidates` | False: show an empty page |
| `funnel` | `applied`, `invited` (reached a test or interview), `started`, `completed` (every step), `selected` |
| `completion_rate` | Completed divided by invited, in percent; null when nobody was invited |
| `steps` | For the test and the interview: `started`, `finished`, `average_score`, `below_pass_mark` |
| `average_score`, `scored`, `score_ranges` | Only candidates with a complete score |
| `marks_hidden` | True: every score is null or empty. Say "Scores are only for the hiring team" |
| `truncated` | True: only the newest 5,000 candidates are included |

404 when the campaign is not in the organisation, or an interviewer is not assigned to it.

## Who sees what

- With `campaigns.read`: every campaign. Otherwise only assigned campaigns.
- With `candidates.read`: also scores, recent interviews and credits. Interviewers see recent interviews of assigned campaigns only.
- People whose data was deleted are not counted.
