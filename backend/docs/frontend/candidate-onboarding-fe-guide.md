# Candidate onboarding: complete frontend integration guide

| | |
|---|---|
| **Feature** | Jobs, and adding candidates to a job without a campaign ("direct hiring"): one by one, from several resumes, or from a CSV/Excel list. Plus one list, profile and edit for everyone |
| **Backend status** | Merged into `develop` |
| **Database** | Needs `alembic upgrade head` (revision `f2c7a9e4b6d8`) on the database you use. Until then these endpoints answer 500 |
| **Worker** | Resume reading and matching run in the background worker (`python -m scripts.worker`). Without it, readings stay `waiting` |
| **Design** | [Verviq AI design](https://claude.ai/artifact/52Xy2WL4bMwp5RTnpMAWf8), page **Organisation panel** |
| **Live API reference** | [Verviq API and database](https://claude.ai/artifact/DDsVoyL67rFhGhcCdeHvTV) (built from `develop`) |
| **Backend contact** | Nisarg |
| **Testing** | Contract read from the code; static checks only. No automated tests were run |

**How to read this guide**
- Sections 1–3: what the feature is and its rules. Read them once.
- Section 4: what to change in your API client **before** wiring any screen.
- Section 5: how your current demo types map to the real API.
- Section 6: every endpoint, with every field, filter, limit, response and error.
- Sections 7–9: step-by-step flows, filters and polling.
- Section 10: edge cases to check in review.
- Sections 11–14: TypeScript types, a service sketch, the not-ready list and the checklist.

---

## Contents

1. [In short](#1-in-short)
2. [Words and business rules](#2-words-and-business-rules)
3. [Screens and routes → APIs](#3-screens-and-routes--apis)
4. [API client: what to add first](#4-api-client-what-to-add-first)
5. [Your demo types → the real API](#5-your-demo-types--the-real-api)
6. [API reference](#6-api-reference)
7. [Flows, step by step](#7-flows-step-by-step)
8. [The candidates list: filters, sorting and paging](#8-the-candidates-list-filters-sorting-and-paging)
9. [Background work: polling and timing](#9-background-work-polling-and-timing)
10. [Edge cases](#10-edge-cases)
11. [TypeScript types](#11-typescript-types)
12. [Service sketch](#12-service-sketch)
13. [Not ready yet](#13-not-ready-yet)
14. [Checklists and open questions](#14-checklists-and-open-questions)

---

## 1. In short

- HR can create **jobs on their own**, without a campaign. Each job has its **own skills**, each one `required` or `preferred`.
- HR can add people to an **active** job without a campaign:
  1. **One person:** upload a resume; the AI fills the form; HR checks and saves.
  2. **Several resumes:** upload many, preview each one next to its fields, then save them one by one or all together.
  3. **CSV/Excel:** the browser reads the file; the backend checks every row; HR adds the ready ones.
- **Saving sends nothing to the person.** The invite comes later, from the profile, and is not built yet.
- After saving with a resume, the backend matches the resume against the **job's skills**, with a quote as evidence per skill.
- **One application in progress per person per organisation**, from any channel: direct, campaign upload or public link. Closed ones (selected, rejected, withdrawn) don't count.
- **One list** shows everyone: people added directly and people from campaigns.

---

## 2. Words and business rules

### 2.1 Words

| Word | Meaning | In the API |
|---|---|---|
| **Job** | One opening, such as "Backend developer". It can exist without a campaign | `/jobs`, `job_id` |
| **Campaign** | An optional hiring drive with a public link | `campaign_id`, `campaign` |
| **Candidate (person)** | One person in one organisation, found by **email** | `candidate_id` |
| **Application** | A person for a job. **This is what the screens show as "a candidate"** | `application_id` |
| **Direct (normal)** | Added by HR without a campaign | `type: "NORMAL"` |
| **Campaign** | Came through a campaign | `type: "CAMPAIGN"` |
| **Resume reading** | An uploaded resume that the backend reads to fill the form. Nobody is added until HR saves | `reading_id` |

> **Use `application_id` in your routes**: `/candidates/[candidateId]` should receive the `application_id`, not `candidate_id`.

### 2.2 Rules the backend enforces

| # | Rule | What the UI sees |
|---|---|---|
| R1 | A person has **at most one application in progress** in the organisation, from any channel | `409 "Already in progress for <job title>."` with `data.application_id` |
| R2 | "In progress" means not withdrawn and stage not `selected` or `rejected` | A rejected person can be added again |
| R3 | People can be added only to an **active** job. `draft` and `closed` refuse | `422` on `body.job_id`: "This job is closed, so nobody new can be added." |
| R4 | A person needs a **resume or a LinkedIn/portfolio link**, an experience band, **≥ 1 skill** and **consent** | `422` with field `body` |
| R5 | A resume reading can be saved with **one** person only | `409 "This resume is already used for another candidate."` |
| R6 | The job of a direct candidate can change only while `stage = applied`, not closed, and before any test was started | `can_change_job: false`; `409` if you try |
| R7 | Only direct (`NORMAL`) people can be edited here | `409 "This candidate came through a campaign. Change them there."` |
| R8 | A job's details (title, description, department, type, experience) lock once a campaign uses it **or** anyone applied | `can_edit_details: false`; `409` if you try |
| R9 | A job's status, openings and skills can **always** change | — |
| R10 | Saving sends **no** email or message | Say so in the success message |
| R11 | Everything is scoped to the logged-in user's organisation | Another organisation's ID gives `404` |

---

## 3. Screens and routes → APIs

### 3.1 From the design

| Design screen (artifact file) | What it does | APIs |
|---|---|---|
| **Jobs** (`OrgJobs`) | List of jobs | `GET /jobs` |
| **Create a job** (`OrgNewJob`) | New job, with skills | `POST /jobs` (edit: `GET /jobs/{id}`, `PATCH /jobs/{id}`) |
| **Candidates** (`OrgCandidates`) | List with search and status filter; "Add a candidate", "Import CSV or Excel" | `GET /candidates` |
| **All candidates, normal and campaign** (`CampAll`) | The same list, both channels | `GET /candidates` (`type` filter) |
| **Add a candidate** (`OrgNewCandidate`) | Empty form; upload the resume | `GET /jobs?status=active`, `POST /resume-readings`, `GET /resume-readings/{id}` |
| **Add a candidate, resume read** (`OrgNewCandidateRead`) | Form filled by AI, "From resume" badges | `GET /resume-readings/{id}`, `GET /resume-readings/{id}/preview` (optional), `POST /candidates` |
| **Import CSV or Excel** (`OrgImportFile`) | Choose the file, download the sample | Nothing: the browser reads the file |
| **Check imported candidates** (`OrgImportReview`) | Ready / Not ready table, inline fixes | `POST /candidates/imports/check` |
| **Import saved** (`OrgImportSaved`) | "N are added" | `POST /candidates/imports/confirm` |
| **Candidate profile** (`OrgCandidate`) | Details, match with evidence, open the resume | `GET /candidates/{application_id}`, `GET /applications/{application_id}/resume`, `GET /applications/{application_id}/resume/link` |
| **Edit candidate** (`OrgCandidateEdit`) | Change details or job | `PATCH /candidates/{application_id}` |
| **Several resumes: preview + fields** | **Not in the design yet** (see §7.4) | `POST /resume-readings`, `GET /resume-readings?ids=…`, `GET /resume-readings/{id}/preview`, `POST /candidates`, `POST /candidates/bulk` |

### 3.2 Your current routes

| Route in `frontend/src/app/(protected)` | Backend |
|---|---|
| `candidates/page.tsx` | `GET /candidates` |
| `candidates/new/page.tsx` | `GET /jobs?status=active`, resume readings, `POST /candidates`, import endpoints |
| `candidates/[candidateId]/page.tsx` | `GET /candidates/{application_id}` + resume endpoints |
| `candidates/[candidateId]/edit/page.tsx` | `GET` + `PATCH /candidates/{application_id}` |
| `candidates/[candidateId]/computers/page.tsx` | Not part of this feature (interview setup, not built for direct candidates) |
| `positions/*` | ⚠ See below |

> ⚠ **Positions vs jobs.** In `features/jobs/types.ts`, a "position" is commented as *"The backend calls it a campaign"*: it has `field`, a description file and topics. **`/jobs` is not that.** `/jobs` is a plain job with skills, used to add people without a campaign. The job picker on the candidate form must use `GET /jobs?status=active`. Please confirm with Nisarg which screen creates `/jobs` (the design's `OrgNewJob`) before wiring `positions/new`.

---

## 4. API client: what to add first

Your `src/lib/api/client.ts` and `errors.ts` already handle the base URL, cookies, the envelope and 401 → refresh → retry. **Four gaps** must be fixed before this feature works.

### 4.1 File upload (required)

`sendJson` always sets `Content-Type: application/json` and `JSON.stringify`s the body. A `FormData` would be sent as `"{}"`. Add an upload method that:
- sends the `FormData` as the body unchanged, and
- does **not** set `Content-Type`; the browser adds `multipart/form-data` with its boundary.

```ts
// Suggested: in client.ts
upload: <T>(path: string, form: FormData, options?: { signal?: AbortSignal }) =>
  request<T>('POST', path, { ...options, body: form, raw: true }),
// and in sendJson: if raw, pass `body` as is and no Content-Type header
```

### 4.2 Timeout for uploads (recommended)

`TIMEOUT_MS = 15_000` applies to every call. A 10 MB resume on a slow connection (or through the ngrok test tunnel) can take longer. Use about **60 s for uploads**.

### 4.3 Keep `data` on errors (required)

`ApiError` keeps only `status`, `message` and `fieldErrors`. Some errors carry details you need:

| Error | `data` you need |
|---|---|
| `409 "Already in progress for …"` | `data.application_id`, to link to that person |
| `500` | `data.correlation_id`, to show or log for the backend |

Add `readonly data: Record<string, unknown> = {}` to `ApiError` and fill it from the envelope.

### 4.4 Form-level errors and the message (required)

`toApiError` turns `"body.email"` into `"email"`, which is right. But:

1. **Form-level errors** come with `field: "body"`. Your mapping makes the key `""` (empty string). Read `fieldErrors[""]` and show it above the form or next to Save. Examples: "Add a resume or a LinkedIn or portfolio link.", "Confirm that the person agreed to share their details.", "Each skill can be listed only once."
2. **The `"Value error, "` prefix.** Rules checked across fields arrive as `"Value error, Add a resume or a LinkedIn or portfolio link."`. Remove a leading `"Value error, "` before showing.
3. **"Cannot be empty" errors on PATCH** arrive as a form-level error with the field name inside the text, for example `"Value error, name: This field cannot be empty."`. If the text matches `^(\w+): (.*)$`, show part 2 next to field part 1.
4. **Lists inside the body** use indexes: `body.skills.2.name` → `skills.2.name`; in bulk, `body.items.3.email` → `items.3.email` (item 3 of your list, from 0); in import, `body.rows.5.city` → `rows.5.city`.
5. **Query errors** look like `query.ids` → `ids`.
6. Pydantic's own messages, such as "String should have at most 200 characters" or "List should have at least 1 item after validation, not 0", aren't friendly. Keep your own zod messages and validate in the browser first, so these rarely show.
7. Your client replaces the message with "Please check the highlighted fields." whenever `data.errors` exists. That's fine, but for **`422` on `body.job_id`** (job closed or missing) show the field message itself, because the job picker may be out of view.

### 4.5 Already handled, no change needed

- Same-origin `/api/v1/...` through the Next.js rewrite; HttpOnly cookies; no `Authorization` header.
- **Writes need our origin.** `POST`/`PATCH` are accepted only when the browser's `Origin` is in the backend's `FRONTEND_URL`/`CORS_ORIGINS`. Otherwise **403 "Requests from this address are not allowed."** Locally, run on `http://localhost:3000`.
- 401 → `POST /auth/refresh` once → retry.

---

## 5. Your demo types → the real API

Your screens currently use demo data (`candidatesService.ts`, `jobsService.ts`). This is how each field maps.

### 5.1 Candidate form (`CandidateInput` in `features/candidates/schema.ts`) → `POST /candidates`

| Your field | API field | Conversion |
|---|---|---|
| `job` (a **title**) | `job_id` | **Send the job's `id`**, not its title. Keep `{id, title}` in the picker |
| `resumeFile` | `resume_reading_id` | The `reading_id` from the upload, not a file name |
| `resumeDetails` | — | Keep it in the browser, to know which fields still match the resume (badges) |
| `linkedin` | `linkedin_url` | **Add `https://`** when missing. Your zod accepts `linkedin.com/in/x`; the backend needs `https://…` |
| `site` | `portfolio_url` | Same: add `https://` |
| `name` | `name` | — |
| `email` | `email` | The backend trims it and stores it in lower case |
| `phone`, `city` | `phone`, `city` | — |
| `experience` (label) | `experience_band` | `Less than 1 year`→`under_1`, `1 to 2 years`→`1_to_2`, `2 to 4 years`→`2_to_4`, `5 years or more`→`5_plus` |
| `role` | `current_role` | — |
| `company` | `current_company` | — |
| `notice` (label) | `notice_period` | `Right away`→`now`, `15 days`→`15_days`, `30 days`→`30_days`, `60 days`→`60_days`, `90 days`→`90_days`; empty → leave out |
| `source` (label) | `found_via` | `Job site`→`job_site`, `Referral`→`referral`, `Campus`→`campus`, `Company website`→`company_website`, `Recruitment agency`→`agency`; empty → leave out |
| `skills[].isFromResume` | `skills[].from_resume` | Same meaning |
| `note` | `team_note` | Up to 2000 characters, several lines allowed |
| `hasAgreed` | `consent` | Must be `true` |

### 5.2 Candidate (`Candidate` type) ← `GET /candidates/{application_id}`

| Your field | API field | Notes |
|---|---|---|
| `id` | `application_id` | Use it in the URL |
| `job` | `job.name` | `job.id` is the job's ID |
| `notice`, `source` | `notice_period`, `found_via` | Values; map them to labels |
| `linkedin`, `site` | `linkedin_url`, `portfolio_url` | — |
| `note` | `team_note` | Private; never show it to the candidate |
| `role`, `company` | `current_role`, `current_company` | — |
| `experience` | `experience_band` | Map to its label. `experience_years` may also be set |
| `resumeFile` | `has_resume` | The file name comes from `GET /applications/{id}/resume` → `filename` |
| `matchPercent` | `match_score` | `null` until matched |
| `skillMatches` | `GET /applications/{id}/resume` → `items[]` | `{skill_name, result: matched/unclear/missing, quote}`. `isFound` = `result === 'matched'`; `evidence` = `quote` |
| `score` | — | Interview score: **not available yet** |
| `status` | `stage` + `on_hold` + `is_closed` | See §5.4 |
| `addedAt` | `created_at` | ISO, UTC |
| `addedBy` | `added_by.name` | `added_by` can be `null` |
| — | `type`, `source`, `campaign`, `can_change_job`, `consent_confirmed_at`, `match_status` | New: use them |

### 5.3 Other demo data

| Demo | Real |
|---|---|
| `openJobs(): OpenJob[]` (`{title, skills: string[]}`) | `GET /jobs?status=active&page_size=100`. For the live match panel, the skills come from `GET /jobs/{id}` → `skills[]` (`{id, name, need}`) |
| `readResume(file)` | `POST /resume-readings` then poll `GET /resume-readings/{id}` |
| `readImportFile(file)` | Read it in the browser yourself (§7.5); no API |
| `getImportIssue` (only the first problem, worked out in the browser) | `POST /candidates/imports/check` → `problems[]` (**all** problems). Keep your local check only as instant feedback |
| `importRows(rows)` → `{savedCount}` | `POST /candidates/imports/confirm` → `{added, skipped, skipped_rows}` |
| `CandidateList.recentCount` | Not provided. Drop it, or use `total` |
| `CandidateList.openJobCount` | `GET /jobs?status=active&page_size=1` → `total` |
| `inviteSetup`, `sendInvite`, `screenSetup`, `checkScreens`, `startInterview` | **Not built for direct candidates** (§13) |

### 5.4 Status badge (`lib/candidateStatus.ts`)

The backend has `stage`, `on_hold` and `is_closed`. Work out your `CandidateStatus` in this order:

| Check, in order | Your status |
|---|---|
| `stage === 'rejected'` | `rejected` |
| `on_hold === true` | `on_hold` |
| `stage === 'selected'` | `shortlisted` |
| `stage === 'test'` or `'interview'` | `in_progress` |
| `stage === 'applied'` | `added` |

- `invited` and `completed` can't be worked out yet: they need the invite and the interview, which aren't built.
- A **withdrawn** person has `is_closed: true` but can still have `stage: applied`. Show "Withdrawn" if you list closed people.

### 5.5 Import row (`ImportRow` type) → API row

| Your field | API field |
|---|---|
| `key` | — (the API numbers rows from 1 in the order sent) |
| `name`, `email`, `phone`, `city`, `job`, `experience`, `skills` | same names |
| `role` | `current_role` |
| `company` | `current_company` |
| `notice` | `can_start_in` |

---

## 6. API reference

**Conventions for every endpoint:**
- Base: `/api/v1`, same origin. Cookies are sent by the browser.
- Every answer is `{"status_code": <same as HTTP>, "message": "<text>", "data": {…}}`. Your client returns `data`.
- IDs are UUID strings. Upper case or missing hyphens are accepted in paths and bodies.
- Times are ISO 8601 in **UTC**; show them in the user's time zone.
- Numbers of years are decimals rounded to 0.1, sent as JSON numbers.
- Unknown body fields are **ignored**, not refused.
- Text fields are **cleaned** by the backend: control characters become spaces, repeated spaces collapse, ends are trimmed (except `team_note`, which keeps line breaks).
- A missing or invalid UUID in the path → **422** (`path.<name>`).

**Common errors** (any endpoint):

| HTTP | `message` | When |
|---|---|---|
| 401 | "Authentication is required." / "Your session has ended. Please log in again." | Not logged in; the client refreshes once |
| 403 | "You do not have permission to perform this action." | Missing permission |
| 403 | "Requests from this address are not allowed." | Write from a non-allowed origin |
| 404 | (specific message) | Not in your organisation, or deleted |
| 422 | "Validation failed." + `data.errors[]` | Validation |
| 500 | "Something went wrong. Please try again later." + `data.correlation_id` | Unexpected |
| 503 | "This service is not available right now. Please try again later." | File storage not set up or down |

### Permissions

| Permission | Allows |
|---|---|
| `candidates.read` | Candidates list and profile; resume match and link |
| `candidates.create` | Resume readings (all four), add one, add bulk, import check/confirm |
| `candidates.update` | Edit a candidate; match a resume again |
| `campaigns.read` **or** `candidates.read` | `GET /jobs`, `GET /jobs/{id}` |
| `campaigns.create` | `POST /jobs` (no `jobs.*` permission yet) |
| `campaigns.update` | `PATCH /jobs/{id}` |
| `candidates.review` only | Can open resumes of people in **campaigns they're assigned to**, but **not** the candidates list or profile |

Hide buttons the user can't use, but always handle 403 as well.

---

### 6.1 Jobs

#### `GET /jobs`: list jobs

`operationId: list_jobs` · permission: `campaigns.read` or `candidates.read`

| Query | Type | Default | Rules | Meaning |
|---|---|---|---|---|
| `search` | string | — | ≤ 200 chars | Part of the **title**, ignoring case. `%` and `_` are taken literally |
| `status` | `draft` \| `active` \| `closed` | all | — | Only this status |
| `page` | int | 1 | ≥ 1 | — |
| `page_size` | int | 20 | 1–100 | — |

- **Order:** newest first. There is no `sort` parameter.
- Lists **every** job of the organisation: ones made in campaigns and ones made alone.

```json
{
  "status_code": 200,
  "message": "Jobs fetched successfully.",
  "data": {
    "items": [
      {
        "id": "6f1c2c1e-9a3b-4d8e-a1c3-0b8f2d7e5a10",
        "title": "Backend developer",
        "department": "Engineering",
        "employment_type": "full_time",
        "experience_min": 2.0,
        "experience_max": 5.0,
        "openings": 3,
        "status": "active",
        "skill_count": 5,
        "active_applications": 12,
        "created_at": "2026-12-25T09:00:00Z"
      }
    ],
    "total": 1, "page": 1, "page_size": 20
  }
}
```

| Field | Type | Notes |
|---|---|---|
| `department` | string | `""` when not set |
| `employment_type` | enum \| null | `full_time`, `part_time`, `contract`, `internship` |
| `experience_min`, `experience_max` | number \| null | Years |
| `skill_count` | int | Skills of the job itself |
| `active_applications` | int | People in progress for this job, from campaigns and direct |

**Job picker on the add screens:** `GET /jobs?status=active&page_size=100`. With more than 100 active jobs, use `search` as the user types.

#### `GET /jobs/{job_id}`: one job

`operationId: get_job` · permission: `campaigns.read` or `candidates.read`

The list item, plus:

```json
{
  "description": "Builds our APIs…",
  "skills": [
    {"id": "1b2c…", "name": "Node.js", "need": "required"},
    {"id": "3d4e…", "name": "Docker", "need": "preferred"}
  ],
  "campaign_count": 0,
  "can_edit_details": true
}
```

| Field | Notes |
|---|---|
| `description` | Plain text. **Never render it as HTML**. Keep line breaks with `white-space: pre-wrap` |
| `skills` | In display order |
| `campaign_count` | Campaigns that use this job |
| `can_edit_details` | `false` when a campaign uses it **or** anyone ever applied. Then make title, description, department, type and experience read-only |

Errors: 404 "This job does not exist in your organisation."

#### `POST /jobs`: create a job (201)

`operationId: create_job` · permission: `campaigns.create`

```json
{
  "title": "Backend developer",
  "description": "Builds our APIs…",
  "department": "Engineering",
  "employment_type": "full_time",
  "experience_min": 2,
  "experience_max": 5,
  "openings": 3,
  "status": "active",
  "skills": [
    {"name": "Node.js", "need": "required"},
    {"name": "Docker", "need": "preferred"}
  ]
}
```

| Field | Type | Required | Default | Rules |
|---|---|---|---|---|
| `title` | string | ✅ | — | 2–255 after trimming |
| `description` | string | | `""` | ≤ 20 000. Line breaks kept |
| `department` | string | | `""` | ≤ 100 |
| `employment_type` | enum \| null | | `null` | `full_time`, `part_time`, `contract`, `internship` |
| `experience_min` | number \| null | | `null` | 0–60, rounded to 0.1 |
| `experience_max` | number \| null | | `null` | 0–60, ≥ `experience_min` |
| `openings` | int | | `1` | 1–100 000 |
| `status` | `draft` \| `active` | | `active` | `closed` → 422. Only `active` takes new people |
| `skills` | array | | `[]` | ≤ 40. `name` 1–120 chars, **unique ignoring case**. `need` = `required` (default, counts ×2 in the match) or `preferred` (×1) |

Response: **201**, `data` = the job as in `GET /jobs/{id}`.

| Error | Field | Message |
|---|---|---|
| 422 | `body.title` | Too short or too long |
| 422 | `body` | "Value error, A new job is a draft or active." |
| 422 | `body` | "Value error, The maximum must not be below the minimum." |
| 422 | `body` | "Value error, Each skill can be listed only once." |
| 422 | `body.skills.N.name` | Empty or too long |

#### `PATCH /jobs/{job_id}`: change a job

`operationId: update_job` · permission: `campaigns.update`

- Send **only what changed**. Sending an unchanged value is fine, **even when details are locked**, because only real changes are checked.
- `skills`, when sent, **replaces the whole list**:
  - Skills are matched by name, ignoring case, so a renamed skill counts as removed plus added.
  - Order follows the list.
  - `[]` removes all skills.
- `null`:
  - **Clears** `employment_type`, `experience_min` and `experience_max`.
  - **Refused** for `title`, `description`, `department`, `openings`, `status` and `skills`, with 422 `body` "Value error, title: This field cannot be empty."
- `status` can go anywhere among `draft`, `active` and `closed`, including back to `active`.
  - Closing doesn't remove anyone; it only stops new additions.

| Error | When | Message |
|---|---|---|
| 409 | Details changed while a campaign uses the job | "A campaign uses this job, so its details change in that campaign. Status, openings and skills can change here." |
| 409 | Details changed after someone applied | "The details of a job cannot change after the first application." |
| 422 `body.experience_max` | Only one bound sent, and it conflicts with the stored other bound | "The maximum must not be below the minimum." |
| 404 | Not found | "This job does not exist in your organisation." |

> When a job's **skills** change, direct candidates already matched against it show `skills_changed: true` on their resume. Offer **"Match again"** (§6.4).

---

### 6.2 Resume readings (AI fills the form)

Permission for all four endpoints: `candidates.create`. A reading isn't tied to a job, so the same reading can be saved for any job, **once**.

#### `POST /resume-readings`: upload one resume (202)

`operationId: start_resume_reading`

- `multipart/form-data` with one field: **`file`**.
- Accepted: `.pdf` or `.docx`, extension in any case. The **content must match the extension**: a renamed `.txt` is refused.
- **Max 10 MB.** Check it in the browser first.
- Refused: `.doc`, images, `.rtf`, `.txt`, `.odt`, files without an extension.
- **One file per request.** For several files, send several requests, 2–3 at a time.

```ts
const form = new FormData();
form.append('file', file);           // the field name must be "file"
await api.upload<ReadingQueued>('/resume-readings', form);
```

```json
{
  "status_code": 202,
  "message": "Reading the resume has started.",
  "data": {
    "reading_id": "a1b2c3d4-…",
    "job_id": "c3d4e5f6-…",
    "status": "queued"
  }
}
```

| Field | Notes |
|---|---|
| `reading_id` | Keep it: send it as `resume_reading_id` when saving |
| `job_id` | The **background job**, not a hiring job. Optional: `GET /background-jobs/{job_id}` |
| `status` | `queued` (background job status) |

| Error | Message | UI |
|---|---|---|
| 413 | "The resume is too large. The limit is 10 MB." | Under the file field |
| 415 | "The resume must be a PDF or DOCX file." | Under the file field |
| 422 `body.file` | Field missing | Bug in your code |
| 503 | "This service is not available right now…" | File storage is down: "Upload failed, try again" |

#### `GET /resume-readings/{reading_id}`: one reading

`operationId: get_resume_reading`

```json
{
  "status_code": 200,
  "message": "Resume reading fetched successfully.",
  "data": {
    "reading_id": "a1b2c3d4-…",
    "filename": "sana-mirza.pdf",
    "status": "ready",
    "fields": {
      "name": "Sana Mirza",
      "email": "sana.mirza@mail.example",
      "phone": "+91 90000 00000",
      "city": "Ahmedabad",
      "experience_years": 3.0,
      "experience_band": "2_to_4",
      "current_role": "Backend developer",
      "current_company": "Quickbasket",
      "linkedin_url": "https://linkedin.com/in/sana",
      "portfolio_url": "https://github.com/sana",
      "skills": ["Node.js", "PostgreSQL", "REST APIs"]
    },
    "is_simulated": false,
    "used": false
  }
}
```

| `status` | Meaning | UI |
|---|---|---|
| `waiting` | Being read (or waiting to retry) | "AI is reading the resume…"; poll (§9); **disable Save** |
| `ready` | `fields` is filled | Fill **empty** form fields; "From resume" badges; skills as "From resume" chips |
| `unreadable` | No text in the file (for example a DOCX that is only images) | "We couldn't read this file. Please type the details." The file **can still be saved** |
| `failed` | Reading failed after 3 tries | Same as `unreadable`. The file can still be saved |

**About `fields`:**
- It's **`null` unless `status` is `ready`**.
- Text values are `""` when the resume doesn't say. Leave those form fields empty and without a badge.
- `experience_years` is a number or `null`. `experience_band` is already worked out from it, ready to preselect.
- `skills`: up to 30, de-duplicated, most relevant first. Can be `[]`.
- `email`, `phone`, `linkedin_url` and `portfolio_url` are read from the text directly when present, so they're reliable. `linkedin_url` and `portfolio_url` always start with `https://` when set.
- The portfolio is found only for github.com, gitlab.com, behance.net and dribbble.com links.
- `email` is lower case.

| Other field | Meaning |
|---|---|
| `filename` | Cleaned file name: folders removed, shortened |
| `is_simulated` | `true` = demo mode, no AI: only name, email, phone and links; `skills` is empty. Show a "Sample result" note |
| `used` | `true` = already saved with a person. Don't offer Save again |

Error: 404 "This resume reading does not exist." (wrong ID, or another organisation's).

#### `GET /resume-readings?ids=…&ids=…`: several at once

`operationId: list_resume_readings`

| Query | Rules |
|---|---|
| `ids` | **Repeat** the parameter: `?ids=A&ids=B`. 1–50. Not comma-separated |

```ts
const qs = new URLSearchParams();
readingIds.forEach((id) => qs.append('ids', id));
await api.get<{ items: Reading[] }>(`/resume-readings?${qs}`);
```

- `data.items` is in **the order you asked**. Duplicates are removed. IDs not found are **left out**, so match items by `reading_id`, not by position.
- 0 IDs or more than 50 → 422 `query.ids`.

#### `GET /resume-readings/{reading_id}/preview`: show the resume

`operationId: preview_resume_reading`

```json
{
  "status_code": 200,
  "message": "Resume preview ready.",
  "data": {
    "reading_id": "a1b2c3d4-…",
    "filename": "sana-mirza.pdf",
    "kind": "pdf",
    "url": "https://…signed-link…",
    "expires_at": "2026-12-25T10:35:00Z",
    "text": ""
  }
}
```

| `kind` | When | Show |
|---|---|---|
| `pdf` | Every PDF, in any reading status | `<iframe src={url} title={`Resume of ${name}`}>` |
| `text` | A DOCX after it was read and had text | `text` in a scrollable box with `white-space: pre-wrap` |
| `none` | A DOCX still `waiting`, `unreadable` or `failed` | "No preview available for this file". For `waiting`, ask again once it's `ready` |

- `url` works for **5 minutes** (`expires_at`). Don't store it, and don't put it in the URL or in TanStack Query cache longer than that: use `staleTime` < 5 min. When the iframe is reopened after `expires_at`, request a new preview.
- The PDF link opens **in the browser** (inline). It's different from the profile's download link.
- Every preview call is **recorded in the history** (who viewed which file). Don't prefetch previews of files the user didn't open.
- If you add a Content-Security-Policy later, `frame-src` must allow the file storage domain.

Error: 404 "This resume reading does not exist."; 503 when storage is down.

---

### 6.3 Adding people

Permission: `candidates.create`. **Nothing is sent to the person.**

#### `POST /candidates`: add one person (201)

`operationId: add_direct_candidate`

```json
{
  "job_id": "6f1c2c1e-…",
  "resume_reading_id": "a1b2c3d4-…",
  "linkedin_url": "https://linkedin.com/in/sana",
  "portfolio_url": "",
  "name": "Sana Mirza",
  "email": "sana.mirza@mail.example",
  "phone": "+91 90000 00000",
  "city": "Ahmedabad",
  "experience_band": "2_to_4",
  "current_role": "Backend developer",
  "current_company": "Quickbasket",
  "notice_period": "30_days",
  "found_via": "referral",
  "skills": [
    {"name": "Node.js", "from_resume": true},
    {"name": "Docker", "from_resume": false}
  ],
  "team_note": "Strong API work.",
  "consent": true
}
```

| Field | Type | Required | Default | Rules and cleaning |
|---|---|---|---|---|
| `job_id` | UUID | ✅ | — | An **active** job of your organisation |
| `resume_reading_id` | UUID \| null | ⬤ | `null` | Not `waiting`, not already used |
| `linkedin_url` | string | ⬤ | `""` | `""`, or starts with `https://`/`http://`; ≤ 500 |
| `portfolio_url` | string | ⬤ | `""` | Same |
| `name` | string | ✅ | — | 1–200 after cleaning |
| `email` | string | ✅ | — | `something@domain.tld`, ≤ 200; trimmed and stored in **lower case** |
| `phone` | string | | `""` | ≤ 40 |
| `city` | string | | `""` | ≤ 200 |
| `experience_band` | enum | ✅ | — | `under_1`, `1_to_2`, `2_to_4`, `5_plus` |
| `current_role` | string | | `""` | ≤ 200 |
| `current_company` | string | | `""` | ≤ 200 |
| `notice_period` | enum \| null | | `null` | `now`, `15_days`, `30_days`, `60_days`, `90_days` |
| `found_via` | enum \| null | | `null` | `job_site`, `referral`, `campus`, `company_website`, `agency` |
| `skills` | array | ✅ | — | **1–40** items; `name` 1–120; **unique ignoring case**; `from_resume` default `false` |
| `team_note` | string | | `""` | ≤ 2000; line breaks kept; private to the team |
| `consent` | boolean | ✅ | — | Must be `true` |

⬤ = **at least one** of `resume_reading_id`, `linkedin_url` and `portfolio_url` must be given.

**What the backend also does:**
- `source`:
  - `found_via: referral` → `REFERRAL`
  - `found_via: job_site` → `JOB_PORTAL`
  - anything else → `HR_MANUAL`
- If the email already belongs to a person (for example someone rejected earlier), that person is **reused**. The new application keeps the name typed now.
- With a resume reading:
  - The file becomes the person's resume.
  - The reading becomes `used: true`.
  - The **match against the job's skills starts in the background**: the profile shows `match_status: "waiting"` at first.
- `experience_years` is kept from the resume only if HR left the band the resume gave. Otherwise it's empty.
- The consent time and the user are recorded (`consent_confirmed_at`).
- `stage` = `applied`.

Response: **201**, `data` = the **profile** (§6.4 `GET /candidates/{application_id}`).

| HTTP | Field | Message (ready to show) | UI |
|---|---|---|---|
| 409 | — | "Already in progress for Backend developer." + `data.application_id` | Show it, with "Open their profile" → `/candidates/{data.application_id}` |
| 409 | — | "The resume is still being read. Try again in a moment." | Keep Save disabled while `waiting` |
| 409 | — | "This resume is already used for another candidate." | Remove the file, or upload it again |
| 404 | — | "This resume reading does not exist." | Ask to upload again |
| 422 | `body.job_id` | "This job does not exist in your organisation." | Reload the jobs |
| 422 | `body.job_id` | "This job is closed, so nobody new can be added." | Reload the jobs (also for `draft`) |
| 422 | `body` | "Value error, Add a resume or a LinkedIn or portfolio link." | Above the resume/links area |
| 422 | `body` | "Value error, Confirm that the person agreed to share their details." | Next to the consent checkbox |
| 422 | `body` | "Value error, Each skill can be listed only once." | Next to skills |
| 422 | `body.email` | "Value error, Enter a complete email." | Next to email |
| 422 | `body.linkedin_url` / `body.portfolio_url` | "Value error, Must start with https://" | Next to the link |
| 422 | `body.skills` | "List should have at least 1 item…" | "Add at least one skill." |
| 422 | `body.name`, `body.skills.N.name` | "Value error, This field is required." | Next to the field |
| 422 | `body.<field>` | "Value error, Must have at most N characters." | Next to the field |

If several form-level rules fail, **only the first** is returned, in this order: resume/link → consent → repeated skill. After fixing one, the next can appear.

#### `POST /candidates/bulk`: add several people for one job (200)

`operationId: add_direct_candidates`

```json
{
  "job_id": "6f1c2c1e-…",
  "items": [
    { "resume_reading_id": "A…", "name": "Sana Mirza", "email": "sana@mail.example",
      "experience_band": "2_to_4", "skills": [{"name": "Node.js", "from_resume": true}],
      "consent": true },
    { "resume_reading_id": "B…", "name": "Asha Rao", "email": "asha@mail.example",
      "experience_band": "under_1", "skills": [{"name": "Excel"}], "consent": true }
  ]
}
```

- `items`: **1–50**, each with the same fields and rules as one person, **without** `job_id`.
- **Validation is for the whole request.** One invalid item gives 422 for everything (field `body.items.<index>.<field>`), and nobody is added. Validate every item in the browser first.
- A missing or closed **job** → 422 `body.job_id`, and nobody is added.
- Otherwise each person is added or skipped **on their own**. The answer is **200 even if some or all were skipped**.

```json
{
  "status_code": 200,
  "message": "Candidates processed successfully.",
  "data": {
    "items": [
      {"index": 0, "added": true,  "application_id": "9e8d…", "problem": ""},
      {"index": 1, "added": false, "application_id": null,
       "problem": "Already in progress for Sales executive."}
    ],
    "added": 1,
    "skipped": 1
  }
}
```

| Field | Notes |
|---|---|
| `index` | Position in **your** `items`, **from 0** |
| `problem` | Ready to show. `""` when added |

**Possible `problem` texts:**
- "Already in progress for <job>."
- "The resume is still being read. Try again in a moment."
- "This resume is already used for another candidate."
- "This resume reading does not exist."

Two items with the **same email**: the first is added, and the second gets "Already in progress for <this job>."

#### `POST /candidates/imports/check`: check a list (200, saves nothing)

`operationId: check_candidate_import`

Read the CSV/XLSX **in the browser**, for example with Papa Parse or SheetJS. Send every row **as text**: no numbers, no dates. Empty cells are `""`, and missing keys count as `""`.

```json
{
  "rows": [
    {
      "name": "Aarav Menon",
      "email": "aarav.menon@mail.example",
      "job": "Backend developer",
      "phone": "+91 90000 00011",
      "city": "Surat",
      "experience": "2 to 4 years",
      "current_role": "Software developer",
      "current_company": "Paperkite",
      "can_start_in": "30 days",
      "skills": "Node.js, PostgreSQL, REST APIs"
    }
  ]
}
```

| Row field | Sample-file column | Required | Accepted values |
|---|---|---|---|
| `name` | Name | ✅ | ≤ 200, otherwise "Could not read name" |
| `email` | Email | ✅ | `x@y.z`, ≤ 200; trimmed, lower case |
| `job` | Job | ✅ | A job **title**: case and extra spaces are ignored. With two jobs of the same title, the newest **active** one is used |
| `phone` | Phone | | ≤ 40 |
| `city` | City | | ≤ 200 |
| `experience` | Experience | | See below |
| `current_role` | Current role | | ≤ 200 |
| `current_company` | Current company | | ≤ 200 |
| `can_start_in` | Can start in | | See below |
| `skills` | Skills | | Separated by `,`, `;` or `\|`. De-duplicated; at most 40 kept, each cut to 120 chars. Can be empty |

**`experience` accepted:**

| Accepted | Example | Saved as |
|---|---|---|
| empty | `""` | nothing |
| years 0–60, decimals allowed, with an optional `+`, `year(s)` or `yr(s)` | `3`, `3.5`, `3 years`, `1 yr`, `5+`, `12yrs` | the band and the years |
| a band label or value, ignoring case and punctuation | `2 to 4 years`, `Less than 1 year`, `5 years or more`, `2_to_4`, `5_plus` | the band |
| ❌ not accepted | `2-4 years`, `5+ years`, `three`, `61`, `1 year 6 months` | "Could not read experience" |

**`can_start_in` accepted:**

| Accepted | Saved as |
|---|---|
| empty | nothing |
| `Right away`, `now` (any case) | `now` |
| `15`, `30`, `60`, `90`, also `30 days`, `30 Days` or `30_days` | that period |
| ❌ `45`, `1 month`, `Immediately`, `ASAP` | "Could not read can start in" |

A single cell longer than **2000 characters** → **422 for the whole request** (`body.rows.<index>.<field>`). Cut long cells in the browser. Between **1 and 1000 rows** per request.

```json
{
  "status_code": 200,
  "message": "List checked successfully.",
  "data": {
    "rows": [
      {"row": 1, "name": "Aarav Menon", "email": "aarav.menon@mail.example",
       "job": "Backend developer", "job_id": "6f1c…", "ready": true, "problems": []},
      {"row": 2, "name": "Imran Qureshi", "email": "",
       "job": "Backend developer", "job_id": "6f1c…", "ready": false, "problems": ["Needs email"]}
    ],
    "ready": 1,
    "with_problems": 1
  }
}
```

| Field | Notes |
|---|---|
| `row` | Position in **your** `rows`, **from 1**. If you show spreadsheet line numbers, add 1 for the header |
| `email` | As cleaned: trimmed, lower case |
| `job_id` | The job found for the title, even when it's closed; `null` if none |
| `problems` | **All** problems of the row, ready to show |

**Problems** (one row can have several):

| Problem | Meaning | Fix in the UI |
|---|---|---|
| `Needs name` | Empty name | Type a name |
| `Could not read name` | Longer than 200 | Shorten |
| `Needs email` | Empty | Type an email |
| `Could not read the email` | Not a valid email, or longer than 200 | Correct it |
| `Needs job` | Empty | Choose a job |
| `Job not found` | No job with this title | Choose from `GET /jobs?status=active` |
| `Job is closed` | The job is `closed` or `draft` | Choose an active job |
| `Could not read experience` | See the table above | Pick a band |
| `Could not read can start in` | See the table above | Pick a period |
| `Could not read phone` / `city` / `current role` / `current company` | Too long | Shorten |
| `Already added` | This email is **in progress** anywhere in the organisation | Remove the row; it would be skipped |
| `Same email twice` | An **earlier** row has this email | Change one, or it's skipped |

`Already added` wins over `Same email twice`. Only the first row with an email can be ready.

#### `POST /candidates/imports/confirm`: add the ready rows (200)

`operationId: confirm_candidate_import`

- Same body as check. Send only the rows HR **ticked**.
- The rows are **checked again**. Only ready rows are added; the rest come back in `skipped_rows`.

```json
{
  "status_code": 200,
  "message": "Candidates added successfully.",
  "data": {
    "added": 5,
    "skipped": 1,
    "skipped_rows": [
      {"row": 2, "name": "…", "email": "…", "job": "…", "job_id": "…",
       "ready": false, "problems": ["Already added"]}
    ]
  }
}
```

- A row that became a problem since the check, for example someone added elsewhere or the job closed, is in `skipped_rows`. Its problem is `Already added` or "This job is closed, so nobody new can be added."
- People added from a list have:
  - `source: CSV_IMPORT`
  - no resume, no links, no `found_via`
  - `consent_confirmed_at: null`
  - skills marked `from_resume: false`, possibly **none**
- ⚠ The design's consent checkbox "These candidates agreed to share their details" **isn't saved by the backend yet**. Keep it required in the UI.

---

### 6.4 List, profile and edit

#### `GET /candidates`: everyone, direct and campaign

`operationId: list_all_candidates` · permission: `candidates.read`. See §8 for how the filters combine.

| Query | Type | Default | Meaning |
|---|---|---|---|
| `search` | string ≤ 200 | — | Part of the **name or email**, ignoring case. Not the job title, not the phone |
| `job_id` | UUID | — | One job |
| `campaign_id` | UUID | — | One campaign |
| `type` | `NORMAL` \| `CAMPAIGN` | both | Channel |
| `stage` | `applied` \| `test` \| `interview` \| `selected` \| `rejected` | all | One stage |
| `include_closed` | boolean | `false` | Also selected, rejected and withdrawn |
| `sort` | `newest` \| `name` | `newest` | `newest`: by date added, newest first. `name`: A→Z, ignoring case |
| `page`, `page_size` | int | 1, 20 | `page_size` 1–100 |

```json
{
  "status_code": 200,
  "message": "Candidates fetched successfully.",
  "data": {
    "items": [
      {
        "application_id": "9e8d…",
        "candidate_id": "77aa…",
        "name": "Sana Mirza",
        "email": "sana.mirza@mail.example",
        "type": "NORMAL",
        "source": "REFERRAL",
        "job": {"id": "6f1c…", "name": "Backend developer"},
        "campaign": null,
        "stage": "applied",
        "on_hold": false,
        "is_closed": false,
        "match_score": 81,
        "created_at": "2026-12-25T10:00:00Z"
      }
    ],
    "total": 1, "page": 1, "page_size": 20
  }
}
```

| Field | Notes |
|---|---|
| `job.name` | The job's **title** |
| `campaign` | `{id, name}`, or `null` for direct people. Show "Direct" |
| `source` | `HR_MANUAL`, `PUBLIC_LINK`, `CSV_IMPORT`, `REFERRAL`, `LINKEDIN`, `JOB_PORTAL`, `ATS_IMPORT`, `OTHER` |
| `is_closed` | Selected, rejected or withdrawn |
| `match_score` | 0–100, or `null` (no resume, or not matched yet). Show "—" |

People of a **deleted campaign** are left out.

#### `GET /candidates/{application_id}`: profile

`operationId: get_candidate_profile` · permission: `candidates.read`

The list item, plus:

```json
{
  "phone": "+91 90000 00000",
  "city": "Ahmedabad",
  "experience_years": 3.0,
  "experience_band": "2_to_4",
  "current_role": "Backend developer",
  "current_company": "Quickbasket",
  "notice_period": "30_days",
  "found_via": "referral",
  "linkedin_url": "https://linkedin.com/in/sana",
  "portfolio_url": "",
  "skills": [
    {"name": "Node.js", "from_resume": true},
    {"name": "Docker", "from_resume": false}
  ],
  "team_note": "Strong API work.",
  "consent_confirmed_at": "2026-12-25T10:00:00Z",
  "has_resume": true,
  "match_status": "ready",
  "added_by": {"id": "u-…", "name": "Priya HR"},
  "can_change_job": true
}
```

| Field | Notes |
|---|---|
| `experience_band` | For campaign people, worked out from their years when known |
| `notice_period`, `found_via` | `null` when not given |
| `skills` | The person's skills as HR saved them (not the match) |
| `team_note` | Private. Never show it on a candidate-facing page |
| `consent_confirmed_at` | `null` for imported and campaign people |
| `has_resume` | When `true`, load the match and the link (below) |
| `match_status` | `waiting`, `ready`, `unreadable`, `failed`, or `null` when there's no resume |
| `added_by` | `null` if unknown (for example people who applied by public link) |
| `can_change_job` | `true` only for `NORMAL`, `stage: applied`, not closed, and no test started |

- **Campaign people:**
  - The extra details are empty (`""`, `null`, `[]`).
  - `can_change_job` is `false`, and the profile can't be edited here.
- **Withdrawn people:** the profile still opens, with `is_closed: true`.

Error: 404 "This candidate does not exist in your organisation."

**Resume on the profile** (existing endpoints; they now also work for direct people):

| Endpoint | Permission | Gives |
|---|---|---|
| `GET /applications/{application_id}/resume` | `candidates.read` (or `candidates.review` for assigned campaigns) | `ResumeRead` (below). 404 when the person has no resume |
| `GET /applications/{application_id}/resume/link` | same | `{url, expires_at}`: a **download** link, 5 minutes. Ask on each click; each call is recorded. 503 if storage is down |
| `POST /applications/{application_id}/resume/match` | `candidates.update` | 202 `{job_id, status}`. Clears the old result at once and matches again against the current job skills |

```json
{
  "application_id": "9e8d…",
  "filename": "sana-mirza.pdf",
  "size": 182344,
  "uploaded_at": "2026-12-25T10:00:00Z",
  "match_status": "ready",
  "match_score": 81,
  "items": [
    {"skill_id": "1b2c…", "skill_name": "Node.js", "result": "matched",
     "quote": "Built REST APIs in Node.js for 2M users"},
    {"skill_id": "3d4e…", "skill_name": "Docker", "result": "missing", "quote": ""}
  ],
  "skills_changed": false,
  "is_simulated": false,
  "note": "A missing word does not mean a missing skill."
}
```

| Field | Notes |
|---|---|
| `match_status` | `waiting`: poll every 3–5 s. `unreadable`: no text, so a person opens the file. `failed`: offer "Match again" |
| `match_score` | Only when `ready`. Required skills count twice, and `unclear` counts half. **Not** an interview score |
| `items` | One per job skill when `ready`. `result`: `matched` / `unclear` / `missing`. `quote` is the exact resume line; `""` when `missing` |
| `skills_changed` | The job's skills changed after the match: show "Skills changed — match again" |
| `is_simulated` | Matched by words, without AI (demo) |
| `note` | **Show it under the match** |

AI evidence supports HR's decision; it **must not** be shown as a pass/fail verdict.

#### `PATCH /candidates/{application_id}`: edit (direct people only)

`operationId: update_direct_candidate` · permission: `candidates.update`

- Send **only what changed**. All fields are optional, plus `job_id`.
- An empty body `{}` is valid and changes nothing.

| Field | Rules |
|---|---|
| `job_id` | Only when `can_change_job` is `true`. Must be **active**. The same job is a no-op. A real change **starts the resume match again** (the profile shows `match_status: "waiting"`) |
| `name`, `email`, `phone`, `city`, `experience_band`, `current_role`, `current_company`, `linkedin_url`, `portfolio_url`, `team_note` | Same rules as when adding. **`null` is refused** |
| `notice_period`, `found_via` | `null` **clears** them |
| `skills` | **Replaces** the list. 1–40, unique ignoring case. `[]` is refused |

**What the backend also does:**
- **Email:**
  - It's the **person's** email: changing it changes it for all their applications in the organisation.
  - Same as now (ignoring case) is a no-op.
  - A new email means the invite must be sent again later.
- **Experience band:** if the new band doesn't fit the stored years, the years are cleared.
- `resume_reading_id` and `consent` can't be changed here; they're ignored if sent.

| HTTP | Message | When |
|---|---|---|
| 409 | "This candidate came through a campaign. Change them there." | `type: CAMPAIGN`: hide Edit for them |
| 409 | "The job can change only before any test or interview starts." | `can_change_job` is `false`: disable the job field |
| 409 | "Another candidate already has this email." | The email belongs to someone else |
| 404 | "This candidate does not exist in your organisation." | Not found, or **withdrawn** |
| 422 | `body.job_id`: "This job is closed…" / "…does not exist…" | New job not active |
| 422 | `body`: "Value error, name: This field cannot be empty." | `null` sent for a field that can't be empty |

Response: 200, `data` = the updated profile.

---

### 6.5 Background job status (optional)

`GET /background-jobs/{job_id}` → `{id, kind, subject_type, subject_id, status, error_code, created_at, started_at, finished_at}`.

- `status`:
  - `queued` → `running` → `done` or `failed`.
  - After a failed try that can be repeated, it goes back to `queued`.
- `error_code`: `timeout`, `worker_stopped`, `unexpected_error`, or `""`.

For resumes, polling the **reading** or the **resume** is simpler and enough.

---

## 7. Flows, step by step

### 7.1 Create a job (`OrgNewJob`)

1. Fill the form. Skills each have a "Required / Preferred" toggle; the default is Required.
2. Save → `POST /jobs`. Disable Save while sending.
   - **201** → go to the job list, or straight to "Add a candidate" with this job chosen.
   - **422** → field errors (§4.4).
3. "Save as draft" → `status: "draft"`. A draft takes no candidates until it's made `active`.

**Edit a job:**
1. Load it with `GET /jobs/{id}`.
2. If `can_edit_details` is `false`, make title, description, department, type and experience read-only, with a one-line note why: "Used by a campaign, or someone has applied."
3. Status, openings and skills stay editable.

**Close a job:** `PATCH {status: "closed"}`. Existing people stay; nobody new can be added.

### 7.2 Candidates list (`OrgCandidates`, `CampAll`)

1. On load: `GET /candidates?page=1&page_size=20`.
2. The search box → `search`, debounced about 300 ms. Reset `page` to 1 on every filter change.
3. Status pills → §8.2. Job, channel and sort controls → `job_id`, `type`, `sort`.
4. Keep the filters in the URL (you already use `nuqs`).
5. Row click → `/candidates/{application_id}`.

| State | UI |
|---|---|
| Loading | Skeleton rows |
| Empty, no filters | "No candidates yet" + "Add a candidate" / "Import" |
| Empty, with filters | "No one matches these filters" + "Clear filters" |
| Error | Message + "Try again" |

### 7.3 Add one candidate (`OrgNewCandidate` → `OrgNewCandidateRead`)

```
Open the page
 ├─ GET /jobs?status=active  →  job picker (needed before Save; can be chosen any time)
 │
 ├─ HR chooses a file
 │    ├─ browser: extension .pdf/.docx and size ≤ 10 MB?  no → show error, stop
 │    └─ POST /resume-readings  (multipart, field "file")  →  reading_id
 │
 ├─ poll GET /resume-readings/{reading_id}   (§9)
 │    ├─ waiting     → "AI is reading the resume…", Save disabled, form usable
 │    ├─ ready       → fill EMPTY fields from `fields`, badge "From resume",
 │    │                 skills → chips "From resume"; preselect experience_band
 │    └─ unreadable / failed → "Please type the details" (file still saved with the person)
 │
 ├─ HR edits
 │    ├─ an edited field loses its "From resume" badge (compare with `fields`)
 │    └─ a skill HR adds → from_resume: false ("Added by you")
 │
 ├─ HR ticks consent → Save → POST /candidates
 │    ├─ 201 → "Sana Mirza is added. Nothing has been sent to them yet."
 │    │         [Open profile] [Add another]
 │    ├─ 409 already in progress → message + link to data.application_id
 │    └─ 422 → field / form errors
```

**Details:**
- **Don't overwrite** what HR already typed when the AI result arrives later. Fill empty fields only, or ask "Use values from the resume?".
- **Replace the file:** upload again → new `reading_id`, and stop polling the old one. Ignore a late result for the old one.
- **Remove the file:** forget the `reading_id`. A LinkedIn or portfolio link is then required.
- **No resume at all:** HR types the details and gives a link.
- **Live match panel** (the design shows a match while typing):
  1. Load the job's skills from `GET /jobs/{job_id}` → `skills[]` (`{name, need}`).
  2. Compare them with the chips, ignoring case.
  3. Weight required ×2 and preferred ×1.
  This is only an **estimate in the browser**. The real match (with quotes) runs after Save and shows on the profile.
- **Preview** (optional): `GET /resume-readings/{id}/preview` when HR opens "View resume".

### 7.4 Several resumes: preview and fields (new screen, needs design)

```
┌───────────────┬──────────────────────────────┬──────────────────────────┐
│ FILES (≤ 50)  │  RESUME PREVIEW              │  EXTRACTED DETAILS       │
│ ✓ sana.pdf    │  PDF: <iframe src=url>       │  same form as 7.3        │
│ ⟳ asha.pdf    │  DOCX: text, pre-wrap        │  [Save this candidate]   │
│ ⚠ kiran.docx  │  none: "No preview"          │                          │
│ ✔ Saved: ravi │                              │                          │
└───────────────┴──────────────────────────────┴──────────────────────────┘
 Job: [Backend developer ▾]          [Save all ready (N)]
```

1. HR chooses the **job** (one job for the batch) and selects files: max 50, each ≤ 10 MB, PDF/DOCX. Show a per-file error for rejected files.
2. Upload each file with `POST /resume-readings`, **2–3 in parallel**. Keep `{file, reading_id, state}` per file.
3. While any reading is `waiting`, poll **`GET /resume-readings?ids=…`** (one call for all), every 2–3 s at first (§9).
4. Click a file:
   - preview → `GET /resume-readings/{id}/preview`
   - form → from `fields`, kept **per file** in browser state
5. **Save one:** `POST /candidates` with that file's form → mark it "Saved" (it will now show `used: true`).
6. **Save all:**
   - Send `POST /candidates/bulk` with every file that's **not saved and not waiting**, and whose form is valid.
   - Map each result by `index` to your list, and show `problem` on the file.
7. Files that are still `waiting` or invalid: leave them out of "Save all" and show why.
8. Sending an already-saved file again is harmless: it's skipped with "This resume is already used for another candidate."

> Each file must have consent ticked; a single "These people agreed…" checkbox for the batch can set `consent: true` on every item.

### 7.5 Import CSV or Excel (`OrgImportFile` → `OrgImportReview` → `OrgImportSaved`)

1. **Download sample:** a CSV with the header `Name,Email,Job,Phone,City,Experience,Current role,Current company,Can start in,Skills` and 2–3 example rows. Use real job titles from `GET /jobs?status=active` if you can.
2. **Read the file in the browser:**
   - **CSV:** Papa Parse with `header: true` and `skipEmptyLines: 'greedy'`.
   - **XLSX:** SheetJS, first sheet, with `raw: false` so numbers and dates come as **text**.
   - **Map the headers** ignoring case, spaces and `_`: `can start in` = `can_start_in` = `notice` = `Can Start In`. Show which columns were not found.
   - **Drop empty rows.**
   - **Cut each cell to 2000 characters**, so one bad cell doesn't fail the whole request.
   - **More than 1000 rows:** check and confirm in parts of 1000, then add up the results. `row` numbers restart at 1 in each part, so keep your own offset.
3. `POST /candidates/imports/check` → the table:
   - Ready rows ticked.
   - Not-ready rows with all their `problems`.
   - Views: All / Ready / Not ready.
4. **Inline fix:**
   - For the job, use a dropdown of titles from `GET /jobs?status=active`.
   - For experience and can-start-in, use dropdowns of the labels.
   - After a change, **call check again** with all rows (debounced), or for that row only and merge.
5. HR ticks "These candidates agreed…" (required in the UI) → `POST /candidates/imports/confirm` with the ticked rows.
6. Result screen:
   - "`added` candidates are added. No invites have been sent."
   - If `skipped > 0`: "`skipped` were left out", with the reasons from `skipped_rows`.

### 7.6 Profile (`OrgCandidate`)

1. `GET /candidates/{application_id}`.
2. If `has_resume`: `GET /applications/{application_id}/resume` for the match with evidence.
   - If `match_status` is `waiting`, poll every 3–5 s (§9).
   - If `skills_changed` is `true`: show "Match again" → `POST /applications/{id}/resume/match`, then poll.
   - If `failed`: show "Match again".
3. "Open resume" → `GET /applications/{id}/resume/link` **on each click**, then `window.open(url)`. It downloads.
4. Buttons:
   - **Edit**: only when `type === 'NORMAL'` and the user has `candidates.update`.
   - **Send interview link** / **Invite**: not built; hide or disable with "Coming soon".
5. Show `type`/`source` ("Added directly · Referral", "Campaign: Campus drive 2026"), `added_by.name` and `created_at`.

### 7.7 Edit (`OrgCandidateEdit`)

1. Load the profile. Disable the job field when `can_change_job` is `false`, with the reason.
2. Save → `PATCH` with **only changed** fields. Compare with the loaded profile.
   - Changed **job**: say "The resume will be matched again for the new job."
   - Changed **email**: say "You'll need to send the invite again."
3. 409 → show the message. 200 → back to the profile, and update the query cache with `data`.

### 7.8 What changes on campaign screens

- Campaign upload check (`POST /campaigns/{id}/uploads`): a person with an application in progress anywhere in the organisation is now a problem row.
- Campaign upload confirm can answer **409** if someone was added elsewhere at the same moment. Nobody is added; check again.
- **Public apply page:** someone already in progress elsewhere gets the usual "check your email" answer. Don't show anything different.
- **Message preview / personal link** for a direct person → **409** "This person was added without a campaign. Messages for them are not available yet." Hide these for `type: NORMAL`.
- **Campaign application report** (`GET /applications/{id}`) and the campaign board → **404** for direct people. Use `GET /candidates/{application_id}`.

---

## 8. The candidates list: filters, sorting and paging

### 8.1 How filters combine

- All filters are combined with **AND**.
- **`include_closed=false` (the default) hides closed people, and that's applied before `stage`.**

| You send | You get |
|---|---|
| nothing | Everyone **in progress**, newest first |
| `stage=rejected` | ⚠ **Nothing**, because rejected people are closed |
| `stage=rejected&include_closed=true` | Rejected people |
| `stage=selected&include_closed=true` | Selected (Shortlisted) people |
| `include_closed=true` | Everyone, including withdrawn |
| `type=NORMAL` | Direct people in progress |
| `campaign_id=X` | People of campaign X in progress (implies `CAMPAIGN`) |
| `type=NORMAL&campaign_id=X` | Nothing (direct people have no campaign) |
| `job_id=X&type=CAMPAIGN` | Campaign people for job X |
| `search=sana` | Name **or** email contains "sana", ignoring case |

### 8.2 Design status pills → query

| Pill | Query | Notes |
|---|---|---|
| All | — | In progress only. Add a "Show closed" toggle → `include_closed=true` |
| Added | `stage=applied` | Includes on-hold people at `applied`; filter `on_hold` on the page |
| In progress | `stage=test` **or** `stage=interview` | Two calls, or one call without `stage` filtered on the page. No multi-stage filter yet |
| Shortlisted | `stage=selected&include_closed=true` | — |
| On hold | — | **No filter yet**: filter `on_hold === true` on the page, or ask backend |
| Rejected | `stage=rejected&include_closed=true` | — |
| Invited, Completed | — | Not available yet |

### 8.3 Sorting and paging

- `sort=newest` (default) or `sort=name`. Nothing else, and no direction parameter.
- Paging: `total` is the count over all pages. Pages = `ceil(total / page_size)`.
- A page past the end returns `items: []` with the real `total`. Go back to the last page.
- `page_size` max is 100; above that → 422.

---

## 9. Background work: polling and timing

Readings and matches run in the **worker**.

| Situation | Typical time |
|---|---|
| A PDF/DOCX with text | 5–20 s |
| A scanned PDF (sent to the AI as a file) | 15–60 s |
| A failed try | Retried after 30 s, then after 60 s. 3 tries in total, each with a 5-minute limit |
| The worker isn't running | Stays `waiting` **forever** |

**Recommended polling:**

| Time since upload | Poll every | UI |
|---|---|---|
| 0–30 s | 2 s | "AI is reading the resume…" |
| 30 s–2 min | 5 s | Add "Taking longer than usual. You can type the details meanwhile." |
| 2–15 min | 15 s | Same; Save stays disabled for this file |
| > 15 min | stop | "Still not read. Remove the file and add a LinkedIn or portfolio link, or try again later." |

- With TanStack Query: `refetchInterval: (query) => isWaiting(query.state.data) ? interval : false`.
- Stop polling when the page closes or the file is removed.
- For many files, poll **one** `GET /resume-readings?ids=…` call, not one call per file.
- The profile's resume match: poll `GET /applications/{id}/resume` every 3–5 s while `match_status` is `waiting`.

---

## 10. Edge cases

Each item gives the situation, then **what happens** and *what the UI should do*.

### 10.1 Upload and reading

- [ ] File > 10 MB → **413**. *Check the size in the browser before uploading.*
- [ ] `.doc`, `.png`, `.txt`, or a `.txt` renamed to `.pdf` → **415**. *Accept `.pdf,.docx` in the file input.*
- [ ] `RESUME.PDF` in capitals → accepted.
- [ ] Password-protected or broken PDF → usually `unreadable` or `failed`. *Allow typing the details; the file can still be saved.*
- [ ] Scanned PDF → read by the AI from the image; slower. *Keep polling.*
- [ ] DOCX that is only images → `unreadable`; preview `kind: none`.
- [ ] DOCX preview while still `waiting` → `kind: none`. *Ask again once `ready`.*
- [ ] Resume with no email → `fields.email` is `""`. *HR must type it.*
- [ ] Resume that lists only a LinkedIn → `linkedin_url` is set, so Save is possible without the file too.
- [ ] Resume with 3 email addresses → the first valid one is used.
- [ ] Experience in the resume over 60 years or unclear → `experience_years: null`, `experience_band: null`. *HR picks the band.*
- [ ] Demo mode → `is_simulated: true`, skills empty. *Show "Sample result"; HR adds skills.*
- [ ] Worker down → `waiting` forever. *Follow §9.*
- [ ] HR uploads a new file while the first is still reading → two readings. *Use only the latest `reading_id`.*
- [ ] Same file uploaded twice → two separate readings; either can be saved once.
- [ ] Preview opened after 5 minutes → the old link fails in the iframe. *Request a new preview.*
- [ ] Upload over a slow connection → may exceed your 15 s client timeout. *Use about 60 s for uploads (§4.2).*
- [ ] Storage not configured → **503** on upload and preview. *"Upload failed, try again later."*

### 10.2 Add one

- [ ] Save double-clicked → the first call adds; the second gets **409 already in progress**. *Disable Save while sending.*
- [ ] Person in progress for another job, direct **or campaign** → **409** "Already in progress for <job>." *Link to `data.application_id`.*
- [ ] Person rejected or selected earlier → **added again**, reusing the same person.
- [ ] Person withdrawn earlier → added again.
- [ ] Email typed with capitals or spaces → saved trimmed and in lower case.
- [ ] Email like `a@b` (no dot after @) → 422 "Enter a complete email."
- [ ] `linkedin.com/in/x` typed without `https://` → 422 unless **you add `https://`**.
- [ ] `"Python"` and `"python"` as skills → 422 form-level. *Block it in the chips input.*
- [ ] 0 skills → 422. 41 skills → 422. *Limit the input to 40.*
- [ ] Skill name > 120 chars → 422 `body.skills.N.name`.
- [ ] No resume and no link → 422 form-level.
- [ ] Consent unticked → 422 form-level.
- [ ] The job was closed or set to draft while the form was open → 422 `body.job_id`. *Reload the job list and ask to pick again.*
- [ ] The job was deleted → 422 `body.job_id` "This job does not exist…".
- [ ] Reading still `waiting` → 409. *Save disabled while waiting.*
- [ ] Reading already used (saved in another tab) → 409.
- [ ] Reading ID of another organisation → 404 "This resume reading does not exist."
- [ ] Name with line breaks or tabs pasted in → cleaned to one line.
- [ ] Team note with line breaks → kept. Over 2000 → 422.
- [ ] Two HR users add the same person at the same moment → one gets 201, the other 409.

### 10.3 Several resumes / bulk

- [ ] One item invalid (for example a missing email) → **422 for the whole request** (`body.items.N.email`); nobody added. *Validate all items before "Save all".*
- [ ] Job closed → 422 `body.job_id`; nobody added.
- [ ] Some added, some skipped → 200; *show each `problem` on its file by `index`.*
- [ ] All skipped → still 200 with `added: 0`. *Don't show a success toast.*
- [ ] Two files of the same person → the first is added, the second "Already in progress for <job>."
- [ ] A file already saved one by one, then "Save all" → skipped "already used". *Exclude saved files.*
- [ ] A file still `waiting` sent in bulk → skipped "still being read". *Exclude waiting files.*
- [ ] More than 50 files → 422. *Limit selection to 50.*

### 10.4 Import

- [ ] Header names in other case, order or spacing → *map them yourself; the API needs the field names.*
- [ ] Extra columns → ignored. Missing optional columns → fine.
- [ ] Excel numbers (phone `9.19E+11`) and dates → *read as text (`raw: false`).*
- [ ] Empty lines at the end → *drop them.*
- [ ] A cell > 2000 chars → 422 for everything. *Cut cells to 2000.*
- [ ] Job title differs only in case or spaces → found.
- [ ] Job title with a typo → `Job not found`.
- [ ] Two jobs with the same title → the newest **active** one is used. *Show `job_id` → title if it matters.*
- [ ] Same email twice → the second row gets `Same email twice`.
- [ ] Email in progress elsewhere → `Already added`.
- [ ] `experience: "5+ years"` → `Could not read experience` (use `5+` or `5 years or more`).
- [ ] `can_start_in: "45"` → `Could not read can start in`.
- [ ] Rows that became problems between check and confirm → in `skipped_rows`.
- [ ] More than 1000 rows → 422. *Split into parts.*
- [ ] 0 rows → 422. *Don't call with an empty file.*
- [ ] Row with no skills → can be added (no minimum for imports). *Later edits must keep ≥ 1 skill.*
- [ ] Imported people have no consent date → `consent_confirmed_at: null`.

### 10.5 List

- [ ] `stage=rejected` without `include_closed=true` → empty. *Always send `include_closed=true` for Shortlisted/Rejected.*
- [ ] `match_score: null` → "—".
- [ ] `campaign: null` → "Direct".
- [ ] Search with `%` or `_` → treated as normal characters.
- [ ] Search by job title or phone → no match (name or email only). *Use the job filter for jobs.*
- [ ] People of a deleted campaign → not listed.
- [ ] A page beyond the end → `items: []`. *Go back to the last page.*
- [ ] `page_size=500` → 422. *Max 100.*

### 10.6 Profile and edit

- [ ] Campaign person → details mostly empty; Edit hidden; `PATCH` would be 409.
- [ ] Withdrawn person → profile opens (`is_closed: true`); `PATCH` → 404. *Hide Edit when `is_closed`.*
- [ ] Rejected or selected person → `can_change_job: false`; other fields can still be edited.
- [ ] Job change after a test started → `can_change_job: false`; 409 if tried.
- [ ] Job change → `match_status` goes to `waiting`, and the score resets to `null`. *Poll the resume.*
- [ ] Email changed to someone else's → 409. Changed to the same email in other case → no change.
- [ ] Email change affects the **person**, so all their applications.
- [ ] `skills: []` in PATCH → 422.
- [ ] `name: null` in PATCH → 422 form-level "name: This field cannot be empty." *Don't send nulls for those fields.*
- [ ] `notice_period: null` → clears it.
- [ ] Experience band changed to one that doesn't fit the stored years → the years are cleared.
- [ ] No resume → `GET /applications/{id}/resume` gives 404. *Use `has_resume` to decide whether to call.*
- [ ] Download link clicked after 5 minutes → fails. *Fetch a new link on every click.*
- [ ] Job skills changed after the match → `skills_changed: true`. *Offer "Match again".*

### 10.7 Jobs

- [ ] Create with `status: "closed"` → 422.
- [ ] Title of 1 character → 422 (min 2).
- [ ] Max experience below min → 422.
- [ ] Duplicate skill names (case) → 422.
- [ ] Edit details of a job used by a campaign, or with applicants → 409. *Use `can_edit_details`.*
- [ ] Send the full edit form with unchanged locked details → fine; only real changes are checked.
- [ ] `title: null` → 422. `employment_type: null` → clears it.
- [ ] Close a job with people in progress → allowed; they stay.

### 10.8 Access and session

- [ ] Only `candidates.read` → no Add/Import/Edit buttons; 403 if called.
- [ ] Only `candidates.review` → **403** on the list and profile. *Don't show the candidates menu.*
- [ ] No `campaigns.create` → can't create jobs; hide "New job".
- [ ] Another organisation's ID in the URL → 404 page.
- [ ] Session ends mid-form → 401 → refresh → retry, without losing the form. If the refresh fails → login, and keep a draft if you can.
- [ ] Write from a frontend on another port or domain → 403 "Requests from this address are not allowed."

---

## 11. TypeScript types

These match the API exactly. Keep them in, for example, `features/candidates/api/types.ts` and `features/jobs/api/types.ts`.

```ts
// Shared
export type Page<T> = { items: T[]; total: number; page: number; page_size: number };
export type Ref = { id: string; name: string };

// Values
export type ExperienceBand = 'under_1' | '1_to_2' | '2_to_4' | '5_plus';
export type NoticePeriod = 'now' | '15_days' | '30_days' | '60_days' | '90_days';
export type FoundVia = 'job_site' | 'referral' | 'campus' | 'company_website' | 'agency';
export type Stage = 'applied' | 'test' | 'interview' | 'selected' | 'rejected';
export type CandidateType = 'NORMAL' | 'CAMPAIGN';
export type CandidateSource =
  | 'HR_MANUAL' | 'PUBLIC_LINK' | 'CSV_IMPORT' | 'REFERRAL'
  | 'LINKEDIN' | 'JOB_PORTAL' | 'ATS_IMPORT' | 'OTHER';
export type ReadingStatus = 'waiting' | 'ready' | 'unreadable' | 'failed';
export type MatchStatus = 'waiting' | 'ready' | 'unreadable' | 'failed';
export type MatchResult = 'matched' | 'unclear' | 'missing';
export type BackgroundJobStatus = 'queued' | 'running' | 'done' | 'failed';

export const EXPERIENCE_BAND_LABELS: Record<ExperienceBand, string> = {
  under_1: 'Less than 1 year', '1_to_2': '1 to 2 years',
  '2_to_4': '2 to 4 years', '5_plus': '5 years or more',
};
export const NOTICE_PERIOD_LABELS: Record<NoticePeriod, string> = {
  now: 'Right away', '15_days': '15 days', '30_days': '30 days',
  '60_days': '60 days', '90_days': '90 days',
};
export const FOUND_VIA_LABELS: Record<FoundVia, string> = {
  job_site: 'Job site', referral: 'Referral', campus: 'Campus',
  company_website: 'Company website', agency: 'Recruitment agency',
};

// Jobs
export type JobStatus = 'draft' | 'active' | 'closed';
export type EmploymentType = 'full_time' | 'part_time' | 'contract' | 'internship';
export type SkillNeed = 'required' | 'preferred';
export type JobListItem = {
  id: string; title: string; department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null; experience_max: number | null;
  openings: number; status: JobStatus;
  skill_count: number; active_applications: number; created_at: string;
};
export type JobSkill = { id: string; name: string; need: SkillNeed };
export type JobDetail = JobListItem & {
  description: string; skills: JobSkill[];
  campaign_count: number; can_edit_details: boolean;
};
export type JobCreate = {
  title: string; description?: string; department?: string;
  employment_type?: EmploymentType | null;
  experience_min?: number | null; experience_max?: number | null;
  openings?: number; status?: 'draft' | 'active';
  skills?: { name: string; need?: SkillNeed }[];
};
export type JobUpdate = Partial<Omit<JobCreate, 'status'>> & { status?: JobStatus };

// Resume readings
export type ReadingQueued = { reading_id: string; job_id: string; status: BackgroundJobStatus };
export type ReadFields = {
  name: string; email: string; phone: string; city: string;
  experience_years: number | null; experience_band: ExperienceBand | null;
  current_role: string; current_company: string;
  linkedin_url: string; portfolio_url: string; skills: string[];
};
export type Reading = {
  reading_id: string; filename: string; status: ReadingStatus;
  fields: ReadFields | null; is_simulated: boolean; used: boolean;
};
export type ReadingPreview = {
  reading_id: string; filename: string; kind: 'pdf' | 'text' | 'none';
  url: string | null; expires_at: string | null; text: string;
};

// Adding
export type SkillItem = { name: string; from_resume: boolean };
export type CandidateFields = {
  resume_reading_id?: string | null;
  linkedin_url?: string; portfolio_url?: string;
  name: string; email: string; phone?: string; city?: string;
  experience_band: ExperienceBand;
  current_role?: string; current_company?: string;
  notice_period?: NoticePeriod | null; found_via?: FoundVia | null;
  skills: SkillItem[]; team_note?: string; consent: true;
};
export type CandidateCreate = CandidateFields & { job_id: string };
export type BulkCreate = { job_id: string; items: CandidateFields[] };
export type BulkResult = {
  items: { index: number; added: boolean; application_id: string | null; problem: string }[];
  added: number; skipped: number;
};

// Import
export type ImportRowInput = {
  name: string; email: string; job: string;
  phone?: string; city?: string; experience?: string;
  current_role?: string; current_company?: string;
  can_start_in?: string; skills?: string;
};
export type ImportRowResult = {
  row: number; name: string; email: string; job: string;
  job_id: string | null; ready: boolean; problems: string[];
};
export type ImportCheck = { rows: ImportRowResult[]; ready: number; with_problems: number };
export type ImportResult = { added: number; skipped: number; skipped_rows: ImportRowResult[] };

// List and profile
export type CandidateListItem = {
  application_id: string; candidate_id: string; name: string; email: string;
  type: CandidateType; source: CandidateSource;
  job: Ref; campaign: Ref | null;
  stage: Stage; on_hold: boolean; is_closed: boolean;
  match_score: number | null; created_at: string;
};
export type CandidateProfile = CandidateListItem & {
  phone: string; city: string;
  experience_years: number | null; experience_band: ExperienceBand | null;
  current_role: string; current_company: string;
  notice_period: NoticePeriod | null; found_via: FoundVia | null;
  linkedin_url: string; portfolio_url: string;
  skills: SkillItem[]; team_note: string;
  consent_confirmed_at: string | null;
  has_resume: boolean; match_status: MatchStatus | null;
  added_by: Ref | null; can_change_job: boolean;
};
export type CandidateUpdate = Partial<{
  job_id: string; name: string; email: string; phone: string; city: string;
  experience_band: ExperienceBand; current_role: string; current_company: string;
  notice_period: NoticePeriod | null; found_via: FoundVia | null;
  linkedin_url: string; portfolio_url: string; skills: SkillItem[]; team_note: string;
}>;
export type CandidateListQuery = {
  search?: string; job_id?: string; campaign_id?: string;
  type?: CandidateType; stage?: Stage; include_closed?: boolean;
  sort?: 'newest' | 'name'; page?: number; page_size?: number;
};

// Profile resume
export type ResumeMatch = {
  application_id: string; filename: string; size: number; uploaded_at: string;
  match_status: MatchStatus; match_score: number | null;
  items: { skill_id: string; skill_name: string; result: MatchResult; quote: string }[];
  skills_changed: boolean; is_simulated: boolean; note: string;
};
export type FileLink = { url: string; expires_at: string };
export type JobQueued = { job_id: string; status: BackgroundJobStatus };
```

---

## 12. Service sketch

A starting point to replace the demo `candidatesService`. It assumes `api.upload` (§4.1).

```ts
import { api } from '@/lib/api/client';

const toQuery = (params: Record<string, string | number | boolean | undefined | null>) => {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') qs.set(key, String(value));
  });
  const text = qs.toString();
  return text ? `?${text}` : '';
};

export const jobsApi = {
  list: (q: { search?: string; status?: JobStatus; page?: number; page_size?: number }, signal?: AbortSignal) =>
    api.get<Page<JobListItem>>(`/jobs${toQuery(q)}`, { signal }),
  activeForPicker: (signal?: AbortSignal) =>
    api.get<Page<JobListItem>>('/jobs?status=active&page_size=100', { signal }),
  detail: (id: string, signal?: AbortSignal) => api.get<JobDetail>(`/jobs/${id}`, { signal }),
  create: (body: JobCreate) => api.post<JobDetail>('/jobs', body),
  update: (id: string, body: JobUpdate) => api.patch<JobDetail>(`/jobs/${id}`, body),
};

export const readingsApi = {
  start: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return api.upload<ReadingQueued>('/resume-readings', form);
  },
  get: (id: string, signal?: AbortSignal) => api.get<Reading>(`/resume-readings/${id}`, { signal }),
  many: (ids: string[], signal?: AbortSignal) => {
    const qs = new URLSearchParams();
    ids.forEach((id) => qs.append('ids', id));
    return api.get<{ items: Reading[] }>(`/resume-readings?${qs}`, { signal });
  },
  preview: (id: string) => api.get<ReadingPreview>(`/resume-readings/${id}/preview`),
};

export const candidatesApi = {
  list: (q: CandidateListQuery, signal?: AbortSignal) =>
    api.get<Page<CandidateListItem>>(`/candidates${toQuery(q)}`, { signal }),
  profile: (id: string, signal?: AbortSignal) => api.get<CandidateProfile>(`/candidates/${id}`, { signal }),
  add: (body: CandidateCreate) => api.post<CandidateProfile>('/candidates', body),
  addBulk: (body: BulkCreate) => api.post<BulkResult>('/candidates/bulk', body),
  checkImport: (rows: ImportRowInput[]) => api.post<ImportCheck>('/candidates/imports/check', { rows }),
  confirmImport: (rows: ImportRowInput[]) => api.post<ImportResult>('/candidates/imports/confirm', { rows }),
  update: (id: string, body: CandidateUpdate) => api.patch<CandidateProfile>(`/candidates/${id}`, body),
  resume: (id: string, signal?: AbortSignal) => api.get<ResumeMatch>(`/applications/${id}/resume`, { signal }),
  resumeLink: (id: string) => api.get<FileLink>(`/applications/${id}/resume/link`),
  matchAgain: (id: string) => api.post<JobQueued>(`/applications/${id}/resume/match`),
};

/** Adds https:// to a link typed without it, as the backend requires. */
export const withScheme = (value: string) => {
  const link = value.trim();
  return !link || /^https?:\/\//i.test(link) ? link : `https://${link}`;
};
```

**Query keys and cache hints (TanStack Query):**

| Data | Key | `staleTime` | Invalidate after |
|---|---|---|---|
| Jobs list | `['jobs', query]` | 30 s | create/update a job |
| Job detail | `['jobs', id]` | 30 s | update that job |
| Candidates list | `['candidates', query]` | 0–15 s | add, bulk, import confirm, edit |
| Profile | `['candidate', id]` | 15 s | edit (or `setQueryData` with the PATCH result) |
| Resume match | `['candidate', id, 'resume']` | 0 while `waiting` | edit with job change, match again |
| Reading(s) | `['reading', id]` / `['readings', ids]` | 0 (polled) | — |
| Preview | `['reading', id, 'preview']` | **≤ 4 min** | when `expires_at` passes |
| Download link | — | **don't cache** | fetch on each click |

---

## 13. Not ready yet

**Don't build against these.**

| Item | Status | Hint for the UI |
|---|---|---|
| Invite / "Send interview link" for direct people; statuses "Invited" and "Completed" | Not built | Hide, or "Coming soon" |
| Tests and interviews for direct people (including the "computers" screen) | Not built | Hide for `type: NORMAL` |
| Interview "Score" column | Not built | Hide, or show "—" |
| "On hold" list filter | Not built | Filter on the page |
| Several stages in one filter | Not built | Two calls, or filter on the page |
| Consent on import confirm | Not saved | Keep the checkbox required in the UI |
| Delete or withdraw a direct candidate | Not built | — |
| Delete a job | Not built | Close it instead |
| A `jobs.*` permission | Uses `campaigns.*` | — |
| Campaign report and board for direct people | 404 by design | Use the candidate profile |
| Messages for direct people | 409 by design | Hide |

---

## 14. Checklists and open questions

### 14.1 Before you start

- [ ] Backend URL set: `NEXT_PUBLIC_BACKEND_BASE_URL` in `frontend/.env.local`, then restart `npm run dev`. For shared testing, ask Nisarg for the current test address. If it's an ngrok address and calls return an HTML "You are about to visit" page, add the header `ngrok-skip-browser-warning: true`.
- [ ] Frontend runs on `http://localhost:3000` (otherwise writes get 403).
- [ ] The database has the migration, and the worker is running (ask Nisarg).
- [ ] `api.upload` added (§4.1), with an upload timeout of about 60 s (§4.2).
- [ ] `ApiError` keeps `data` (§4.3); form-level errors and the `"Value error, "` prefix handled (§4.4).

### 14.2 Before you say "done"

- [ ] Values sent, labels shown (§5, §11).
- [ ] `job_id` (not title) sent; links get `https://`; `consent: true`.
- [ ] 422 field errors next to fields; form-level errors above the form; 409 messages shown as given.
- [ ] "Already in progress" links to `data.application_id`.
- [ ] Polling follows §9 and stops; one batched call for many files.
- [ ] Preview and download links never stored; fresh on each open or click.
- [ ] Shortlisted/Rejected filters send `include_closed=true`.
- [ ] Buttons hidden by permission and by `type` / `is_closed` / `can_change_job` / `can_edit_details`; 403 still handled.
- [ ] Loading, empty, error and success states on every screen.
- [ ] Invite, score, computers and messages hidden or disabled for direct people.
- [ ] Every edge case in §10 checked.

### 14.3 Open questions (please answer to Nisarg)

1. **Positions vs jobs:** which screen creates `/jobs`? Is `positions/*` campaigns, or should it become jobs (§3.2)?
2. **Several-resumes screen:** will the design add it (§7.4)?
3. **On hold** and **multi-stage** filters: needed in the backend, or is filtering on the page enough for now?
4. **Import consent:** should the backend save it? Then confirm will need `consent: true`.
5. Anything in this guide that doesn't match what you see: tell Nisarg before working around it.
