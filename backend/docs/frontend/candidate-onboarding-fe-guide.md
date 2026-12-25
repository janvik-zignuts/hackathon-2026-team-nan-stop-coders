# Candidate onboarding: frontend integration guide

| | |
|---|---|
| **Feature** | Jobs, and adding candidates without a campaign (direct hiring) |
| **Backend status** | Committed on `feat/candidate-onboard` (`ae67d2a`). **Not merged, not deployed.** Static checks only; no API has been called yet |
| **Before you can call it** | The branch is merged and `alembic upgrade head` has run on the database you use |
| **Design** | [Verviq AI design](https://claude.ai/artifact/52Xy2WL4bMwp5RTnpMAWf8), page **Organisation panel** |
| **Live API docs** | [Verviq API and database](https://claude.ai/artifact/DDsVoyL67rFhGhcCdeHvTV), updated after the merge to `develop` |
| **Backend contact** | Nisarg |

---

## 1. In short

- HR can now create **jobs on their own** (no campaign), each with its own skills.
- HR can add candidates to a job **without a campaign**, in three ways:
  1. **One person:** upload a resume, the AI fills the form, HR checks it and saves.
  2. **Several resumes:** upload many, preview each one next to its fields, then save them one by one or all together.
  3. **CSV or Excel:** check the rows, then add the ready ones.
- **Saving sends nothing to the candidate.** The invite comes later, from the profile, and is not built yet.
- **New rule for everyone:** a person can have only **one application in progress** in the organisation, from any channel. "Closed" (selected, rejected, withdrawn) doesn't count.
- One list shows **everyone**, direct and campaign.

---

## 2. Words used

| Word | Meaning |
|---|---|
| **Job** | One opening, such as "Backend developer" |
| **Campaign** | An optional hiring drive with a public link. It can hire for several jobs |
| **Candidate** | One person in one organisation, found by email |
| **Application** | A candidate for a job. `type: "NORMAL"` = added directly, without a campaign. `type: "CAMPAIGN"` = through a campaign |
| **Resume reading** | An uploaded resume that the backend reads to fill the form. Nobody is added until HR saves |
| `application_id` | The ID used for a candidate's profile and edit pages (`/candidates/{application_id}`) |

---

## 3. Design screens and the APIs they use

| Design screen (file in the artifact) | What it does | APIs |
|---|---|---|
| **Jobs** (`OrgJobs`) | List of jobs | `GET /jobs` |
| **Create a job** (`OrgNewJob`) | New job with skills | `POST /jobs`, `PATCH /jobs/{job_id}` |
| **Candidates** (`OrgCandidates`) | List with search and status filter; buttons "Add a candidate" and "Import CSV or Excel" | `GET /candidates` |
| **All candidates, normal and campaign** (`CampAll`) | The same list, both channels | `GET /candidates` |
| **Add a candidate** (`OrgNewCandidate`) | Empty form, upload the resume | `GET /jobs?status=active`, `POST /resume-readings`, `GET /resume-readings/{id}` |
| **Add a candidate, resume read** (`OrgNewCandidateRead`) | Form filled by the AI, with "From resume" badges | `GET /resume-readings/{id}`, `GET /resume-readings/{id}/preview` (optional), `POST /candidates` |
| **Import CSV or Excel, pop-up** (`OrgImportFile`) | Choose the file, download the sample | Nothing yet: the file is read in the browser |
| **Check imported candidates** (`OrgImportReview`) | Ready / Not ready table, inline edit | `POST /candidates/imports/check` |
| **Candidates, import saved** (`OrgImportSaved`) | "N are added" message | `POST /candidates/imports/confirm` |
| **Candidate profile** (`OrgCandidate`) | Details, match with evidence, open resume | `GET /candidates/{application_id}`, `GET /applications/{application_id}/resume`, `GET /applications/{application_id}/resume/link` |
| **Edit candidate details** (`OrgCandidateEdit`) | Change details or job | `PATCH /candidates/{application_id}` |
| **Several resumes, preview and fields** | **Not in the design yet** (see §7.3) | `POST /resume-readings`, `GET /resume-readings?ids=…`, `GET /resume-readings/{id}/preview`, `POST /candidates`, `POST /candidates/bulk` |

---

## 4. Rules for every call

### 4.1 Base URL and login

- Call the **same origin**: `/api/v1/...`. The Next.js rewrite sends it to the backend.
- **Do not send any token or `Authorization` header.** Login sets HttpOnly cookies (`verviq_access`, `verviq_session`), and the browser sends them by itself.
- **Writes** (`POST`, `PATCH`) are accepted only with our site's `Origin` header. The browser adds it on same-origin calls. A write from elsewhere gets **403**.
- When a call gets **401**, call `POST /auth/refresh` once and repeat the call. If that fails too, go to login. This is the same as every other screen.

### 4.2 Headers

| Request | Header |
|---|---|
| JSON body | `Content-Type: application/json` |
| File upload | `multipart/form-data`. **Do not set it yourself**: let the browser set it from `FormData`, with the boundary |
| All | Nothing else |

### 4.3 Every answer has the same shape

```json
{ "status_code": 200, "message": "Jobs fetched successfully.", "data": { } }
```

`status_code` is the same as the HTTP status. `data` is always an object.

### 4.4 Errors

| HTTP | When | `data` |
|---|---|---|
| 401 | Not logged in / session ended | `{}` |
| 403 | No permission, or the write did not come from our site | `{}` |
| 404 | Not found in your organisation | `{}` |
| 409 | Conflict; the `message` is ready to show | Sometimes extra details, e.g. `application_id` |
| 413 | File too large | `{}` |
| 415 | Not a PDF or DOCX | `{}` |
| 422 | Validation failed | `{"errors": [{"field": "body.email", "error": "Value error, Enter a complete email."}]}` |
| 500 | Unexpected | `{"correlation_id": "…"}`; show "Something went wrong" and log the ID |

**Reading 422 errors:**
- `field` is the path: `body.email`, `body.skills.0.name`, `query.ids`, `body.job_id`.
- Remove `body.` / `query.` to find the form field.
- **Form-level** problems (more than one field) come with `field: "body"`, e.g. "Add a resume or a LinkedIn or portfolio link." Show them at the top of the form or next to the Save button.
- Remove the leading `"Value error, "` before showing the text.
- Pydantic's own messages (e.g. "List should have at least 1 item after validation, not 0") are not user friendly. For those, show your own text: required, too long, and so on.

### 4.5 Lists

All lists use `page` (from 1) and `page_size` (1–100, default 20) and return:
```json
{ "items": [ ], "total": 42, "page": 1, "page_size": 20 }
```

### 4.6 Other conventions

- IDs are UUID strings. Upper case and missing hyphens are accepted.
- Times are ISO 8601 in UTC (`2026-12-25T10:30:00Z`); show them in the user's time zone.
- Work that takes time answers **202** with a job; you then poll for the result.

---

## 5. Values and labels

Send the **value**; show the **label**.

| Field | Value → label |
|---|---|
| `experience_band` | `under_1` Less than 1 year · `1_to_2` 1 to 2 years · `2_to_4` 2 to 4 years · `5_plus` 5 years or more |
| `notice_period` ("Can start in") | `now` Right away · `15_days` 15 days · `30_days` 30 days · `60_days` 60 days · `90_days` 90 days |
| `found_via` ("How they found you") | `job_site` Job site · `referral` Referral · `campus` Campus · `company_website` Company website · `agency` Recruitment agency |
| `type` | `NORMAL` Added directly · `CAMPAIGN` From a campaign |
| `source` | `HR_MANUAL`, `PUBLIC_LINK`, `CSV_IMPORT`, `REFERRAL`, `LINKEDIN`, `JOB_PORTAL`, `ATS_IMPORT`, `OTHER` |
| `stage` | `applied`, `test`, `interview`, `selected`, `rejected` |
| Job `status` | `draft`, `active`, `closed` |
| Job `employment_type` | `full_time`, `part_time`, `contract`, `internship` |
| Skill `need` | `required` (counts twice in the match), `preferred` |
| Reading `status` | `waiting`, `ready`, `unreadable`, `failed` |
| Preview `kind` | `pdf`, `text`, `none` |
| Resume `match_status` | `waiting`, `ready`, `unreadable`, `failed` |

**Status badge in the candidates list.** The backend gives `stage` and `on_hold`; map them like this:

| Backend | Badge in the design |
|---|---|
| `on_hold: true` | On hold |
| `stage: applied` | Added |
| `stage: test` or `interview` | In progress |
| `stage: selected` | Shortlisted |
| `stage: rejected` | Rejected |

"Invited" and "Completed" need the invite and the interview steps, which are not built yet.

---

## 6. API reference

Permissions are checked by the backend. Hide buttons the user cannot use, but always handle 403 too.

### 6.1 Jobs

There is no `jobs.*` permission yet. Reading needs `campaigns.read` **or** `candidates.read`, creating `campaigns.create`, and changing `campaigns.update`.

#### `GET /jobs`: list jobs

| Query | Type | Notes |
|---|---|---|
| `search` | string ≤ 200 | Part of the title |
| `status` | `draft` / `active` / `closed` | Use `active` for the job picker on the add screens |
| `page`, `page_size` | int | §4.5 |

```json
{
  "status_code": 200, "message": "Jobs fetched successfully.",
  "data": {
    "items": [{
      "id": "6f1c…", "title": "Backend developer", "department": "Engineering",
      "employment_type": "full_time", "experience_min": 2.0, "experience_max": 5.0,
      "openings": 3, "status": "active", "skill_count": 5,
      "active_applications": 12, "created_at": "2026-12-25T09:00:00Z"
    }],
    "total": 1, "page": 1, "page_size": 20
  }
}
```

Lists every job: those made in campaigns and those made alone. Newest first.

#### `POST /jobs`: create a job (201)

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

| Field | Rules |
|---|---|
| `title` | **Required**, 2–255 |
| `description` | ≤ 20 000, plain text. Never render it as HTML |
| `department` | ≤ 100 |
| `experience_min/max` | 0–60, max ≥ min |
| `openings` | 1–100 000, default 1 |
| `status` | `draft` or `active` (default). `closed` gets 422 |
| `skills` | ≤ 40; names 1–120, **unique ignoring case**; `need` default `required` |

The answer is the job, as in `GET /jobs/{job_id}`.

#### `GET /jobs/{job_id}`: one job

Everything in the list item, plus:
```json
{ "description": "…", "skills": [{"id": "…", "name": "Node.js", "need": "required"}],
  "campaign_count": 0, "can_edit_details": true }
```

#### `PATCH /jobs/{job_id}`: change a job

Send **only what changed**. `skills`, when sent, **replaces the whole list**.
- `title`, `description`, `department`, `openings`, `status` and `skills` cannot be `null` (422).
- `employment_type`, `experience_min` and `experience_max` can be `null` to clear them.

| Error | When | Show |
|---|---|---|
| 409 | Details (title, description, department, type, experience) are **locked**: a campaign uses the job, or someone applied. Check `can_edit_details` first and make those fields read-only | The `message` |
| 404 | Not in your organisation | "Job not found" |

`status`, `openings` and `skills` can **always** change. `closed` means nobody new can be added.

### 6.2 Resume readings (the AI fills the form)

Permission: `candidates.create`.

#### `POST /resume-readings`: upload one resume (202)

`multipart/form-data`, field **`file`**: PDF or DOCX, **≤ 10 MB**.

```js
const form = new FormData();
form.append("file", file);
const res = await fetch("/api/v1/resume-readings", { method: "POST", body: form });
```

```json
{ "status_code": 202, "message": "Reading the resume has started.",
  "data": { "reading_id": "a1b2…", "job_id": "c3d4…", "status": "queued" } }
```

| Error | When |
|---|---|
| 413 | Over 10 MB. Also check the size in the browser before uploading |
| 415 | Not a PDF/DOCX, or the content does not match the extension |

One file per call. For several files, send one call per file (2–3 at a time is plenty).

#### `GET /resume-readings/{reading_id}`: one reading

```json
{
  "reading_id": "a1b2…",
  "filename": "sana-mirza.pdf",
  "status": "ready",
  "fields": {
    "name": "Sana Mirza", "email": "sana.mirza@mail.example", "phone": "+91 90000 00000",
    "city": "Ahmedabad", "experience_years": 3.0, "experience_band": "2_to_4",
    "current_role": "Backend developer", "current_company": "Quickbasket",
    "linkedin_url": "https://linkedin.com/in/sana", "portfolio_url": "https://github.com/sana",
    "skills": ["Node.js", "PostgreSQL", "REST APIs"]
  },
  "is_simulated": false,
  "used": false
}
```

| `status` | Do |
|---|---|
| `waiting` | Show "AI is reading the resume…", poll again in 2–3 s |
| `ready` | Fill empty fields from `fields`; mark them "From resume"; add `skills` as "From resume" chips |
| `unreadable` | "We could not read this file. Please type the details." The file **can still be saved** |
| `failed` | Same as `unreadable` |

- `fields` is present only when `ready`. Any value can be empty (`""` or `null`): leave that field empty and without a badge.
- `is_simulated: true`: demo mode (no AI); show a small "Sample result" note.
- `used: true`: this resume is already saved with a candidate.
- **Stop polling** after about 2 minutes and show "Taking longer than usual".

#### `GET /resume-readings?ids=…&ids=…`: several at once

Repeat `ids` (1–50). The answer has the items **in the order asked**; IDs not found are left out.
```json
{ "items": [ { "reading_id": "A", "status": "ready", "...": "..." },
             { "reading_id": "B", "status": "waiting", "fields": null, "...": "..." } ] }
```

#### `GET /resume-readings/{reading_id}/preview`: show the resume

```json
{ "reading_id": "a1b2…", "filename": "sana-mirza.pdf", "kind": "pdf",
  "url": "https://…signed…", "expires_at": "2026-12-25T10:35:00Z", "text": "" }
```

| `kind` | Show |
|---|---|
| `pdf` | `<iframe src={url} title="Resume of …">`. Opens in the browser. **Valid 5 minutes**: if the iframe is reopened after `expires_at`, ask again. Don't store the URL |
| `text` | A DOCX (browsers can't show it): show `text` in a scrollable box with `white-space: pre-wrap` |
| `none` | "No preview available for this file" |

Each preview is recorded in the history (who viewed which file).

### 6.3 Adding candidates

Permission: `candidates.create`. **Nothing is sent to the candidate.**

#### `POST /candidates`: add one person (201)

```json
{
  "job_id": "6f1c…",
  "resume_reading_id": "a1b2…",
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

| Field | Required | Rules |
|---|---|---|
| `job_id` | ✅ | An **active** job |
| `resume_reading_id` | One of these three | From `POST /resume-readings`; must not be `waiting` or already used |
| `linkedin_url`, `portfolio_url` | One of these three | Must start with `https://` or `http://`, ≤ 500. **Add `https://` yourself** if HR types `linkedin.com/in/x` |
| `name` | ✅ | 1–200 |
| `email` | ✅ | Valid; saved in small letters; ≤ 200 |
| `phone` | | ≤ 40 |
| `city` | | ≤ 200 |
| `experience_band` | ✅ | §5 |
| `current_role`, `current_company` | | ≤ 200 |
| `notice_period`, `found_via` | | §5, or leave out |
| `skills` | ✅ ≥ 1 | ≤ 40, names 1–120, **unique ignoring case**. `from_resume: true` for AI skills, `false` for "Added by you" |
| `team_note` | | ≤ 2000; private to the team |
| `consent` | ✅ must be `true` | The "candidate agreed" checkbox |

The answer (201) is the **profile** (§6.4).

| Error | `message` (ready to show) | Do |
|---|---|---|
| 409 + `data.application_id` | "Already in progress for Backend developer." | Show it, with a link to that candidate's profile |
| 409 | "The resume is still being read. Try again in a moment." | Disable Save while `waiting` |
| 409 | "This resume is already used for another candidate." | Remove the file, or refresh |
| 404 | "This resume reading does not exist." | Ask to upload again |
| 422 `body.job_id` | "This job is closed…" / "…does not exist…" | Refresh the job list |
| 422 `body` | "Add a resume or a LinkedIn or portfolio link." / "Confirm that the person agreed…" / "Each skill can be listed only once." | Show at the top / next to Save |
| 422 `body.<field>` | Field problems | Next to the field |

#### `POST /candidates/bulk`: add several people for one job (200)

```json
{ "job_id": "6f1c…", "items": [ { "...same fields as one person, without job_id..." } ] }
```
1–50 items. **Each person is checked separately**: problems skip only that person.

```json
{ "items": [
    {"index": 0, "added": true,  "application_id": "…", "problem": ""},
    {"index": 1, "added": false, "application_id": null, "problem": "Already in progress for Sales executive."}
  ],
  "added": 1, "skipped": 1 }
```
- `index` is the item's position in your list.
- A closed or missing **job** gives 422 for the whole request, and nobody is added.
- Validation (422) is for the whole body: fix all items before sending.

#### `POST /candidates/imports/check`: check a list (200, saves nothing)

Read the CSV/XLSX **in the browser** (e.g. Papa Parse / SheetJS) and send each row **as text**. Empty cells are `""`.

```json
{ "rows": [
  { "name": "Aarav Menon", "email": "aarav.menon@mail.example", "job": "Backend developer",
    "phone": "+91 90000 00011", "city": "Surat", "experience": "2 to 4 years",
    "current_role": "Software developer", "current_company": "Paperkite",
    "can_start_in": "30 days", "skills": "Node.js, PostgreSQL, REST APIs" }
] }
```

| Column (sample file header) | Row field | Notes |
|---|---|---|
| Name | `name` | **Required** |
| Email | `email` | **Required** |
| Job | `job` | **Required**: the job **title**. Case and extra spaces are ignored |
| Phone | `phone` | |
| City | `city` | |
| Experience | `experience` | Years (`3`, `3.5 years`, `5+`) or a label (`2 to 4 years`) |
| Current role | `current_role` | |
| Current company | `current_company` | |
| Can start in | `can_start_in` | `Right away`, `15`, `30`, `60`, `90`, or `30 days` |
| Skills | `skills` | Separated by commas |

1–1000 rows per request.

```json
{ "rows": [
    {"row": 1, "name": "Aarav Menon", "email": "aarav.menon@mail.example", "job": "Backend developer",
     "job_id": "6f1c…", "ready": true, "problems": []},
    {"row": 3, "name": "Imran Qureshi", "email": "", "job": "Backend developer",
     "job_id": "6f1c…", "ready": false, "problems": ["Needs email"]}
  ],
  "ready": 1, "with_problems": 1 }
```

**Row problems** (ready to show; one row can have several):

| Problem | Meaning |
|---|---|
| `Needs name` | Name empty |
| `Needs email` | Email empty |
| `Could not read the email` | Not a valid email |
| `Needs job` | Job empty |
| `Job not found` | No job with this title |
| `Job is closed` | The job is closed or a draft |
| `Already added` | In progress somewhere in the organisation |
| `Same email twice` | An earlier row has the same email |
| `Could not read experience` / `can start in` / `phone` / … | Value not understood or too long |

- `row` = the position in **your** `rows` list, from 1 (not the spreadsheet line number: add 1 for the header if you show that).
- After HR edits a row inline, call **check again** with the updated rows.
- In the job dropdown for an inline fix, use titles from `GET /jobs?status=active`.

#### `POST /candidates/imports/confirm`: add the ready rows (200)

Send the rows HR **ticked** (same shape as check). They are checked again; only ready rows are added.
```json
{ "added": 5, "skipped": 1,
  "skipped_rows": [ {"row": 2, "...": "...", "ready": false, "problems": ["Already added"]} ] }
```
⚠ The design's checkbox "These candidates agreed to share their details" **is not saved by the backend yet**. Keep it required in the UI; the backend will add it later.

### 6.4 List, profile and edit

Permission: `candidates.read` (list, profile) and `candidates.update` (edit).

#### `GET /candidates`: everyone, direct and campaign

| Query | Type | Notes |
|---|---|---|
| `search` | ≤ 200 | Part of the name **or** email |
| `job_id` | UUID | One job |
| `campaign_id` | UUID | One campaign |
| `type` | `NORMAL` / `CAMPAIGN` | Channel |
| `stage` | §5 | One stage |
| `include_closed` | bool, default `false` | Also selected, rejected, withdrawn |
| `sort` | `newest` (default) / `name` | |
| `page`, `page_size` | | §4.5 |

```json
{ "items": [{
    "application_id": "…", "candidate_id": "…", "name": "Sana Mirza",
    "email": "sana.mirza@mail.example", "type": "NORMAL", "source": "REFERRAL",
    "job": {"id": "6f1c…", "name": "Backend developer"},
    "campaign": null, "stage": "applied", "on_hold": false, "is_closed": false,
    "match_score": 81, "created_at": "2026-12-25T10:00:00Z"
  }], "total": 1, "page": 1, "page_size": 20 }
```
- `job.name` is the job **title**.
- `campaign` is `{id, name}` or `null`.
- `match_score` is `null` until the resume is read: show "—".
- The design's "Score" column (interview score) is not part of this list yet.
- **On "Hold":** the design filters by status. Use `stage` for Added / In progress / Shortlisted / Rejected. On hold has no filter yet: filter on the page, or ask the backend.

#### `GET /candidates/{application_id}`: profile

Everything in the list item, plus:
```json
{
  "phone": "+91 90000 00000", "city": "Ahmedabad",
  "experience_years": 3.0, "experience_band": "2_to_4",
  "current_role": "Backend developer", "current_company": "Quickbasket",
  "notice_period": "30_days", "found_via": "referral",
  "linkedin_url": "https://linkedin.com/in/sana", "portfolio_url": "",
  "skills": [{"name": "Node.js", "from_resume": true}, {"name": "Docker", "from_resume": false}],
  "team_note": "Strong API work.",
  "consent_confirmed_at": "2026-12-25T10:00:00Z",
  "has_resume": true, "match_status": "ready",
  "added_by": {"id": "…", "name": "Priya HR"},
  "can_change_job": true
}
```
For a **campaign** person, the extra details are empty and `can_change_job` is `false`.

**Resume on the profile** (existing APIs, which now also work for direct candidates):

| API | Gives |
|---|---|
| `GET /applications/{application_id}/resume` | `match_status`, `match_score`, `items[] {skill_id, skill_name, result: matched/unclear/missing, quote}`, `skills_changed`, `is_simulated`. Show `quote` as the evidence |
| `GET /applications/{application_id}/resume/link` | `{url, expires_at}`: a **download** link for "Open resume" (5 minutes) |
| `POST /applications/{application_id}/resume/match` | 202: match again (e.g. after `skills_changed`). Needs `candidates.update` |

#### `PATCH /candidates/{application_id}`: edit (only `NORMAL`)

Send **only what changed**. All fields as in "add one", all optional, plus `job_id`.
- `notice_period` and `found_via` can be `null` to clear them.
- `skills`, when sent, **replaces** the list.
- Other fields cannot be `null`.

| Case | Result |
|---|---|
| Change `job_id` while `can_change_job: true` | 200; the resume match starts again for the new job's skills |
| Change `job_id` when `can_change_job: false` | 409 "The job can change only before any test or interview starts." Disable the job field |
| Change `email` | 200. Show "The invite must be sent again" |
| `email` already used by another candidate | 409 "Another candidate already has this email." |
| A `CAMPAIGN` person | 409 "This candidate came through a campaign…". Hide Edit for `type: CAMPAIGN` |
| New job closed | 422 `body.job_id` |

The answer is the updated profile.

### 6.5 Polling a background job (optional)

`GET /background-jobs/{job_id}` → `{id, kind, subject_type, subject_id, status: queued/running/done/failed, error_code, created_at, …}`. For resumes, polling the reading is simpler and enough.

---

## 7. Scenarios, step by step

### 7.1 Create a job (`OrgNewJob`)

1. Form → `POST /jobs`. Disable Save while sending.
2. 201 → go to the job or the jobs list.
3. 422 → show field errors (`body.title`, `body.skills.1.name`, …).

**Edit an existing job:** load `GET /jobs/{id}`. If `can_edit_details: false`, make the title, description, department, type and experience read-only, with a short note why. Status, openings and skills stay editable.

### 7.2 Add one candidate (`OrgNewCandidate` → `OrgNewCandidateRead`)

```
Choose job (GET /jobs?status=active)
   │
Choose file ──► check type/size in browser ──► POST /resume-readings ──► reading_id
   │                                                     │
   │                                   poll GET /resume-readings/{id} every 2–3 s
   │                                                     │
   │                 waiting: "AI is reading the resume…"   (disable Save)
   │                 ready: fill empty fields, "From resume" badges, skill chips
   │                 unreadable/failed: "Please type the details"
   │
HR edits: an edited field loses its "From resume" badge; added skills = "Added by you"
   │
Tick "The candidate agreed…" → Save → POST /candidates
   │
201 → "Sana Mirza is added. Nothing is sent yet." [Open the profile] [Add another]
```

- **No resume:** HR fills a LinkedIn/portfolio link and types the details.
- **Replace file:** upload again → new `reading_id`; forget the old one.
- **Remove file:** forget the `reading_id`; a link is then required.
- **Match panel on the right:** the design shows a live match while typing. Compute it **in the browser** from the job's skills (`GET /jobs/{id}` → `skills`) and the chips. The real resume match runs after Save and appears on the profile.
- **Don't overwrite** what HR already typed with AI values that arrive later. Fill empty fields only, or ask.

### 7.3 Several resumes, preview and fields (new screen, not in the design yet)

```
┌──────────────┬──────────────────────────┬───────────────────────┐
│ FILES        │  RESUME PREVIEW          │  EXTRACTED DETAILS    │
│ ✓ sana.pdf   │   PDF iframe / DOCX text │  form, as in 7.2      │
│ ⟳ asha.pdf   │                          │  [Save this candidate]│
│ ⚠ kiran.pdf  │                          │                       │
└──────────────┴──────────────────────────┴───────────────────────┘
                                         [Save all ready (N)]
```
1. Choose the job; select files (**max 50**, each ≤ 10 MB, PDF/DOCX).
2. Upload each with `POST /resume-readings` (2–3 in parallel); keep `reading_id` per file.
3. Poll `GET /resume-readings?ids=…` every 2–3 s while any is `waiting`.
4. On click: `GET /resume-readings/{id}/preview` → iframe or text; form on the right from `fields`.
5. Save:
   - **One:** `POST /candidates` → mark the file "Saved" (it then shows `used: true`).
   - **All:** `POST /candidates/bulk` with the not-yet-saved ones → show each `problem` on its file.
6. Sending an already-saved file again is harmless: it is skipped with "already used".

### 7.4 Import CSV or Excel (`OrgImportFile` → `OrgImportReview` → `OrgImportSaved`)

1. "Download sample file": columns as in §6.3.
2. HR chooses a file → parse it in the browser → map the headers to row fields. Match the headers ignoring case and spaces.
3. `POST /candidates/imports/check` → table: **Ready** rows ticked, **Not ready** rows with their `problems`, view filters All / Ready / Not ready.
4. Inline edit → check again.
5. Tick "These candidates agreed…" (required in the UI) → `POST /candidates/imports/confirm` with the ticked ready rows.
6. Message: "`added` candidates are added. `skipped` rows were left out. No invites are sent yet."

**Large files:** > 1000 rows → send in parts of 1000 and add up the results.

### 7.5 Candidates list (`OrgCandidates`, `CampAll`)

- Search box → `search` (debounce 300 ms).
- Status pills → `stage` (see §5). "All" sends nothing.
- Job / channel filters → `job_id`, `type`.
- "Show closed" toggle → `include_closed=true`.
- Row action → profile `/candidates/{application_id}`.

### 7.6 Profile and edit (`OrgCandidate`, `OrgCandidateEdit`)

- Load `GET /candidates/{application_id}`. If `has_resume`, also `GET /applications/{id}/resume` for the match with evidence.
- "Open resume" → `GET /applications/{id}/resume/link` → open `url` (it downloads).
- Edit → `PATCH` with only what changed. Disable the job field when `can_change_job: false`. Hide Edit for `CAMPAIGN`.
- **"Send interview link":** not built yet. Hide it or disable it with "Coming soon".

### 7.7 Changes you will see on campaign screens

- `POST /campaigns/{id}/uploads` rows can show "Already in this campaign, or has another application in progress".
- `/uploads/confirm` can answer **409** if someone was added elsewhere at the same moment. Nobody is added; check again.
- **Public apply page:** someone already in progress elsewhere gets the usual "check your email" answer. Show nothing different.
- **Message preview and personal link** for a direct candidate → **409** "This person was added without a campaign…". Hide these actions for `type: NORMAL`.
- **Campaign report** (`GET /applications/{id}`) and the board give **404** for direct candidates: use `GET /candidates/{application_id}`.

---

## 8. Edge cases to review

**Uploads and readings**
- [ ] File > 10 MB is refused in the browser before upload (and the backend's 413 is handled)
- [ ] `.txt` renamed to `.pdf` → 415 message
- [ ] Scanned PDF → may take longer; still fills the form
- [ ] DOCX with no text → `unreadable`; preview `kind: none`; HR types the details; Save still works with the file
- [ ] Reading never finishes (worker down) → stop after ~2 min, show a message
- [ ] HR replaces the file while the first is still reading → ignore the old result
- [ ] Preview opened after 5 minutes → new preview call
- [ ] `is_simulated: true` → "Sample result" note

**Add one / several**
- [ ] Save pressed twice quickly → disable the button; a second call can give 409, so show that the person was added
- [ ] Person already in progress (direct or campaign) → 409 with a link via `data.application_id`
- [ ] Same person rejected earlier → can be added again
- [ ] Email typed in capitals → saved in small letters
- [ ] Same skill twice ("Python", "python") → blocked in the UI
- [ ] LinkedIn typed without `https://` → add it before sending
- [ ] No resume and no link → form error
- [ ] Consent not ticked → form error
- [ ] The job closed while the form was open → 422 `body.job_id`; reload the jobs
- [ ] Bulk: some added, some skipped → each file shows its own result
- [ ] Bulk: a file saved singly, then "Save all" → skipped, no duplicate

**Import**
- [ ] Headers in another order or case → still mapped
- [ ] Empty lines at the end → don't send them
- [ ] Job title differs only in case or spaces → found
- [ ] Same email twice in the file → second row "Same email twice"
- [ ] Row fixed inline → check again before confirm
- [ ] Rows changed between check and confirm (someone added elsewhere) → confirm reports them in `skipped_rows`
- [ ] More than 1000 rows → split

**List / profile / edit**
- [ ] `match_score: null` → "—"
- [ ] `campaign: null` → show "Direct"
- [ ] Campaign person opened in the profile → no edit, extras empty
- [ ] Changing the job after a test started → field disabled; 409 handled
- [ ] Email changed → "Send the invite again" note
- [ ] Another candidate's email → 409 message

**Access**
- [ ] User with only `candidates.read` → no Add/Import buttons; 403 handled
- [ ] Reviewer-only user (`candidates.review`) → no access to this list (403)
- [ ] Another organisation's ID in the URL → 404 page
- [ ] Session ended mid-form → 401 → refresh → retry, without losing the form

---

## 9. Not ready yet (please don't build against these)

| Item | Status |
|---|---|
| Invite / "Send interview link" for direct candidates, and the "Invited" / "Completed" statuses | Not built |
| Tests and interviews for direct candidates | Not built; they need steps for a job without a campaign |
| Consent on import confirm | Not saved yet |
| "On hold" filter in the list | Not built; filter on the page for now |
| Interview "Score" column in the candidates list | Not built |
| Job permissions | Uses `campaigns.*` for now |

---

## 10. Suggested TypeScript types

```ts
type ApiResponse<T> = { status_code: number; message: string; data: T };
type Page<T> = { items: T[]; total: number; page: number; page_size: number };
type FieldError = { field: string; error: string };

type ExperienceBand = "under_1" | "1_to_2" | "2_to_4" | "5_plus";
type NoticePeriod = "now" | "15_days" | "30_days" | "60_days" | "90_days";
type FoundVia = "job_site" | "referral" | "campus" | "company_website" | "agency";
type Stage = "applied" | "test" | "interview" | "selected" | "rejected";
type ReadingStatus = "waiting" | "ready" | "unreadable" | "failed";

type JobSkill = { id: string; name: string; need: "required" | "preferred" };
type Job = {
  id: string; title: string; department: string;
  employment_type: "full_time" | "part_time" | "contract" | "internship" | null;
  experience_min: number | null; experience_max: number | null;
  openings: number; status: "draft" | "active" | "closed";
  skill_count: number; active_applications: number; created_at: string;
  description?: string; skills?: JobSkill[]; campaign_count?: number; can_edit_details?: boolean;
};

type ReadFields = {
  name: string; email: string; phone: string; city: string;
  experience_years: number | null; experience_band: ExperienceBand | null;
  current_role: string; current_company: string;
  linkedin_url: string; portfolio_url: string; skills: string[];
};
type Reading = {
  reading_id: string; filename: string; status: ReadingStatus;
  fields: ReadFields | null; is_simulated: boolean; used: boolean;
};
type Preview = {
  reading_id: string; filename: string; kind: "pdf" | "text" | "none";
  url: string | null; expires_at: string | null; text: string;
};

type SkillItem = { name: string; from_resume: boolean };
type CandidateInput = {
  resume_reading_id?: string; linkedin_url?: string; portfolio_url?: string;
  name: string; email: string; phone?: string; city?: string;
  experience_band: ExperienceBand; current_role?: string; current_company?: string;
  notice_period?: NoticePeriod; found_via?: FoundVia;
  skills: SkillItem[]; team_note?: string; consent: true;
};
type Ref = { id: string; name: string };
type CandidateListItem = {
  application_id: string; candidate_id: string; name: string; email: string;
  type: "NORMAL" | "CAMPAIGN"; source: string; job: Ref; campaign: Ref | null;
  stage: Stage; on_hold: boolean; is_closed: boolean;
  match_score: number | null; created_at: string;
};
type CandidateProfile = CandidateListItem & {
  phone: string; city: string; experience_years: number | null;
  experience_band: ExperienceBand | null; current_role: string; current_company: string;
  notice_period: NoticePeriod | null; found_via: FoundVia | null;
  linkedin_url: string; portfolio_url: string; skills: SkillItem[]; team_note: string;
  consent_confirmed_at: string | null; has_resume: boolean;
  match_status: ReadingStatus | null; added_by: Ref | null; can_change_job: boolean;
};
type ImportRow = {
  name: string; email: string; job: string; phone: string; city: string;
  experience: string; current_role: string; current_company: string;
  can_start_in: string; skills: string;
};
type ImportRowResult = {
  row: number; name: string; email: string; job: string;
  job_id: string | null; ready: boolean; problems: string[];
};
```

---

## 11. Checklist before you say "done"

- [ ] All calls go through the shared API client (same origin, cookies, 401 → refresh)
- [ ] Values sent, labels shown (§5)
- [ ] 422 errors mapped to fields; `"Value error, "` removed; form-level errors shown
- [ ] 409 messages shown as given
- [ ] Polling stops when done, and after ~2 minutes
- [ ] No preview URL stored; a new one after 5 minutes
- [ ] Buttons hidden by permission; 403 still handled
- [ ] Direct candidates: invite, message, report and edit actions hidden or disabled where §7.7 and §9 say
- [ ] Loading, empty, error and success states on every screen
- [ ] Questions, or anything that does not match: tell Nisarg before working around it
