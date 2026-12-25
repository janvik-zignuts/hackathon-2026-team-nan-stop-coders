# Candidate onboarding: flow and review test cases

- **Branch:** `feat/candidate-onboard` (not merged, not deployed)
- **Status of checks:** static checks only. None of these cases have been run yet
- **Rules page:** [direct-candidates.md](../backend/logic/direct-candidates.md) · **FE note:** [direct candidates](../frontend/integrations/2026-12-25-direct-candidates-initial.md), [campaign change 03](../frontend/integrations/2026-12-25-campaign-flow-change-03.md)

## 1. The flow in short

```
Job (the vacancy)  ──┬── + Campaign  → CAMPAIGN application (campus drive, public link, HR list upload)
                     └── no campaign → NORMAL application   (HR adds directly: form, resumes, CSV)
Candidate = one person per organisation, found by email
Rule: one application IN PROGRESS per person per organisation, from any channel
```

**Direct onboarding (new):**

1. HR creates a job with its own skills: `POST /jobs`.
2. HR adds people for that job in one of three ways:
   - **One person:** upload the resume (`POST /resume-readings`). The worker reads it: text first, and only a scanned PDF goes to the AI as a file. HR checks the filled form, then saves (`POST /candidates`).
   - **Several resumes for one job:** one reading per file, refreshed together (`GET /resume-readings?ids=…`), each shown with `GET /resume-readings/{id}/preview` next to its fields, then saved with `POST /candidates/bulk`.
   - **CSV/Excel list:** the browser sends the rows; check first (`/candidates/imports/check`), then add the ready rows (`/candidates/imports/confirm`).
3. Saving creates a `NORMAL` application at stage `applied`, plus its profile. If there is a resume, its skill match against the job's own skills starts. **No message is sent.**
4. HR sees everyone, from campaigns and direct, in `GET /candidates`. The profile is `GET /candidates/{application_id}`, and edits go through `PATCH /candidates/{application_id}`.

**Rule changes for campaigns:** one job per person per campaign, and nobody can be in progress in two places. "Closed" (selected, rejected or withdrawn) doesn't count, so the person can apply again later.

**Not built yet for `NORMAL` applications:** the invite, and tests and interviews (steps for a job without a campaign). The campaign reports give 404, and messages give 409.

## 2. Before testing

| # | Setup |
|---|---|
| S1 | Use a **staging or local database, not the shared one**, unless the team agreed. Run `alembic upgrade head`; `alembic current` must show `e9b4d7c1a3f6` |
| S2 | Run the API **and** the worker: `python -m scripts.worker`. Without the worker, readings and matches stay `waiting` |
| S3 | `.env`: `OPEN_AI_API_KEY`, `EXTRACTION_OPEN_AI_MODEL=gpt-4o-mini`, `AI_PROVIDER=openai`. Some cases use `AI_PROVIDER=demo` |
| S4 | Users: **HR** (all `campaigns.*` and `candidates.*`), **Reader** (`candidates.read` only), **Reviewer** (`candidates.review` only), and one user in a **second organisation** |
| S5 | Files: a PDF with text, a DOCX, a **scanned PDF** (image only), a DOCX with no text, a file over 10 MB, a `.txt`, and a `.txt` renamed to `.pdf` |
| S6 | One published campaign with two active jobs (for the rule cases) |

Every answer is `{status_code, message, data}`. Where a case says "422", `data.errors[]` must name the field.

## 3. Test cases

### A. Migrations

| ID | Case | Steps | Expected |
|---|---|---|---|
| A1 | Single head | `alembic heads` | Only `e9b4d7c1a3f6 (head)` |
| A2 | Upgrade | `alembic upgrade head` on an empty or staging database | New tables `job_skill`, `resume_reading`, `application_profile`. On `application`: `uq_application_campaign_id_candidate_id` and `uq_application_active_candidate` exist, and `uq_application_campaign_job_id_candidate_id` is gone |
| A3 | Downgrade (staging only) | `alembic downgrade e52c8a0f3b71`, then `upgrade head` | Both run without errors; the old index comes back after the downgrade |

### B. Jobs

| ID | Case | Steps | Expected |
|---|---|---|---|
| B1 | Create | HR `POST /jobs` `{title:"Python Developer", skills:[{name:"Python"},{name:"SQL",need:"preferred"}]}` | 201. `status:"active"`, 2 skills, `can_edit_details:true`, `campaign_count:0` |
| B2 | Title too short | `title:"A"` | 422 `body.title` |
| B3 | Closed on create | `status:"closed"` | 422 "A new job is a draft or active." |
| B4 | Experience order | `experience_min:5, experience_max:2` | 422 |
| B5 | Repeated skill | skills `Python` and `python` | 422 "Each skill can be listed only once." |
| B6 | List and filter | `GET /jobs?search=pyth&status=active` | The job is listed, with `skill_count` and `active_applications` |
| B7 | Replace skills | `PATCH` with `skills:[{name:"Python"},{name:"Django"}]` | `SQL` is soft-deleted and `Django` added; `GET` shows 2 skills in order |
| B8 | Status and openings always change | Job used by a campaign: `PATCH {status:"closed", openings:3}` | 200 |
| B9 | Details locked by a campaign | Job used by a campaign: `PATCH {title:"New"}` | 409: details change in the campaign |
| B10 | Details locked by an application | Job with one direct candidate: `PATCH {description:"…"}` | 409 "The details of a job cannot change after the first application." |
| B11 | Explicit null | `PATCH {title:null}` | 422 "title: This field cannot be empty." |
| B12 | Same value is no change | `PATCH` with the current title | 200, no error even when locked |
| B13 | Permissions | Reader: `GET /jobs` and `POST /jobs` | 200 and 403 |
| B14 | Other organisation | Second org's user: `GET /jobs/{job_id}` | 404 |

### C. Reading a resume

| ID | Case | Steps | Expected |
|---|---|---|---|
| C1 | PDF with text | `POST /resume-readings` (multipart `file`) | 202 `{reading_id, job_id, status:"queued"}` |
| C2 | Poll until ready | `GET /resume-readings/{reading_id}` | First `waiting`, then `ready` with `fields`: name, email, phone, city, `experience_years`, `experience_band`, role, company, links, skills. `used:false` |
| C3 | DOCX | Upload the DOCX | Same as C2 |
| C4 | Scanned PDF | Upload the scanned PDF (`AI_PROVIDER=openai`) | `ready`, filled from the page images. In `ai_usage_event`, `model` = `EXTRACTION_OPEN_AI_MODEL` |
| C5 | DOCX with no text | Upload it | `unreadable`, `fields:null` |
| C6 | Demo mode | `AI_PROVIDER=demo`, upload a PDF with text | `ready`, `is_simulated:true`, name and contacts filled, `skills:[]` |
| C7 | Contacts read without AI | Resume with email, phone and a LinkedIn URL | These values come from the text, even if the AI answered differently |
| C8 | Too large | File over 10 MB | 413 |
| C9 | Wrong type | `.txt` file; `.txt` renamed to `.pdf` | 415 for both |
| C10 | Other organisation | Second org's user reads a `reading_id` of org 1 | 404 |
| C11 | AI fails | Wrong API key, then wait for the retries | Reading becomes `failed`; the job status shows failed |
| C12 | Fallback model | `EXTRACTION_OPEN_AI_MODEL` empty | Works, and `ai_usage_event.model` = `OPEN_AI_MODEL` |

### D. Add one person (`POST /candidates`)

| ID | Case | Steps | Expected |
|---|---|---|---|
| D1 | Happy path with a resume | Ready reading + all required fields, `consent:true` | 201 profile: `type:"NORMAL"`, `stage:"applied"`, `campaign:null`, `has_resume:true`, `match_status:"waiting"`, then `ready` with a score against the job's own skills. Reading shows `used:true` |
| D2 | Link instead of a resume | No `resume_reading_id`, `linkedin_url` given | 201, `has_resume:false` |
| D3 | No resume and no link | Neither | 422 "Add a resume or a LinkedIn or portfolio link." |
| D4 | No consent | `consent:false` | 422 "Confirm that the person agreed…" |
| D5 | No skills / repeated skill | `skills:[]`; `Python` twice | 422 for each |
| D6 | Bad email / bad link | `email:"meera@"`; `linkedin_url:"linkedin.com/in/x"` | 422 "Enter a complete email." / "Must start with https://" |
| D7 | Job closed or draft | Closed job; then a draft job | 422 `body.job_id` "This job is closed…" (also for a draft, see known points) |
| D8 | Job of another org / unknown | Unknown `job_id` | 422 `body.job_id` "This job does not exist…" |
| D9 | Reading still waiting | Save right after the upload | 409 "The resume is still being read…" |
| D10 | Reading used twice | Save person A with reading R, then person B with R | Second: 409 "This resume is already used…" |
| D11 | In progress elsewhere (direct) | Add Meera for job 1, then for job 2 | Second: 409 "Already in progress for Python Developer." with `data.application_id` |
| D12 | In progress elsewhere (campaign) | Meera applied in a campaign; HR adds her directly | 409 with the campaign job's title |
| D13 | Same person, email case | First `Meera@Mail.example`, later (after closing) `meera@mail.example` | One `candidate` row only |
| D14 | Re-add after closing | Reject Meera's application, then add her again | 201, a new application |
| D15 | Nothing is sent | After D1, `GET /messages` / `message` table | No message for this application |
| D16 | Source | `found_via:"referral"` / `"job_site"` / `"campus"` / none | `source` = `REFERRAL` / `JOB_PORTAL` / `HR_MANUAL` / `HR_MANUAL` |
| D17 | Candidate type | A new email; an email that first came through a campaign | New: `candidate.type = NORMAL`; existing keeps `CAMPAIGN` |
| D18 | Years from the resume | Resume says 3 years; HR keeps band `2_to_4` / changes it to `5_plus` | `experience_years` 3.0 / null |
| D19 | Permissions | Reader tries to add | 403 |
| D20 | Two clicks at once | Send D1 twice in parallel (new person) | One 201 and one 409; never two applications |

### E. Several resumes (preview, fields, `POST /candidates/bulk`)

| ID | Case | Steps | Expected |
|---|---|---|---|
| E6 | Refresh many at once | Upload 3 files, then `GET /resume-readings?ids=A&ids=B&ids=C` | `items` in the order A, B, C with each `status`; `waiting` ones turn `ready` on later calls |
| E7 | Unknown or other-org IDs | Add a random ID and an ID of org 2 | Those are left out, no error |
| E8 | Too many / none | 51 IDs; no `ids` | 422 |
| E9 | PDF preview | `GET /resume-readings/{id}/preview` for a PDF | `kind:"pdf"`, a `url` that **opens in the browser** (not a download), `expires_at` about 5 minutes ahead; the link stops working after that |
| E10 | DOCX preview | Same for a DOCX with text | `kind:"text"`, `url:null`, `text` has the resume text |
| E11 | Nothing to show | DOCX without text | `kind:"none"`, empty `text` |
| E12 | Scanned PDF | Preview a scanned PDF | `kind:"pdf"`; the pages show in the iframe |
| E13 | Preview is recorded | After E9 | Audit event `direct_candidate.resume_previewed` with the file ID |
| E14 | Other organisation / permissions | Org 2 user previews an org 1 reading; Reader previews | 404; 403 |
| E15 | Downloads unchanged | `GET /applications/{id}/resume/link` | Still a **download** link, as before |
| E1 | Mixed batch | 3 items: valid, in progress elsewhere, valid | 200. `added:2, skipped:1`; the second item has `problem` "Already in progress for …" |
| E2 | Same email twice in one batch | Two items with one email | First added; second skipped with "Already in progress…" |
| E3 | Same reading in two items | Same `resume_reading_id` | Second skipped "already used" |
| E4 | Closed job | `job_id` of a closed job | 422 for the whole request, nothing added |
| E5 | Limits | 0 items; 51 items | 422 |

### F. Import a list

Sample rows (send all values as text):

| name | email | job | experience | can_start_in | skills |
|---|---|---|---|---|---|
| Asha | asha@mail.example | python developer | 3 | 30 | Python, SQL |
| | ravi@mail.example | Python Developer | | | |
| Kiran | kiran@ | Python Developer | | | |
| Neha | neha@mail.example | Unknown Job | | | |
| Asha 2 | ASHA@mail.example | Python Developer | | | |
| Om | om@mail.example | Python Developer | abc | 45 | |
| Meera | (in progress elsewhere) | Python Developer | | | |

| ID | Case | Steps | Expected |
|---|---|---|---|
| F1 | Check | `POST /candidates/imports/check` with the rows above | Row 1 ready (job found ignoring case, `job_id` set). Row 2 `Needs name`. Row 3 `Could not read the email`. Row 4 `Job not found`. Row 5 `Same email twice`. Row 6 `Could not read experience`, `Could not read can start in`. Row 7 `Already added`. `ready:1, with_problems:6` |
| F2 | Missing job | Row without `job` | `Needs job` |
| F3 | Closed job | Row naming a closed job | `Job is closed` |
| F4 | Check saves nothing | After F1 | No new candidates or applications |
| F5 | Confirm | `POST /candidates/imports/confirm`, same rows | `added:1, skipped:6`; `skipped_rows` hold the reasons. Asha: `source CSV_IMPORT`, band `2_to_4`, years 3.0, notice `30_days`, skills `Python`, `SQL` (`from_resume:false`), no consent date |
| F6 | Confirm is checked again | Run confirm twice | Second: Asha skipped as `Already added` |
| F7 | Values that read | `experience`: `2 to 4 years`, `5+`, `3.5 years`; `can_start_in`: `Right away`, `15 days`, `90` | All accepted with the right band or period |
| F8 | Two jobs, one title | Active and closed jobs both "Tester" | The active one is used |
| F9 | Limits | 0 rows; 1001 rows | 422 |

### G. List (`GET /candidates`)

| ID | Case | Steps | Expected |
|---|---|---|---|
| G1 | All channels | No filters | Direct (`NORMAL`, `campaign:null`) and campaign people (`campaign {id,name}`) together, newest first |
| G2 | Closed hidden by default | Reject one person | Hidden; shown with `include_closed=true` and `is_closed:true` |
| G3 | Filters | `job_id`, `campaign_id`, `type=NORMAL`, `stage=applied` | Only matching rows; `total` matches |
| G4 | Search | Part of a name; part of an email | Found either way |
| G5 | Sort | `sort=name` | A to Z |
| G6 | Deleted campaign | Delete a campaign with people | Its people are not listed |
| G7 | Score | Direct person whose match is ready | `match_score` 0 to 100 |
| G8 | Permissions | Reviewer (only `candidates.review`) | 403 |

### H. Profile (`GET /candidates/{application_id}`)

| ID | Case | Steps | Expected |
|---|---|---|---|
| H1 | Direct person | After D1 | All form fields, `skills` with `from_resume`, `team_note`, `consent_confirmed_at`, `added_by {id,name}` = HR, `can_change_job:true` |
| H2 | Campaign person | `application_id` from a campaign | 200; extras empty, `can_change_job:false` |
| H3 | Resume and evidence | `GET /applications/{id}/resume` and `/resume/link` for a direct person | Match items for the job's skills with quotes; a download link |
| H4 | Other organisation | Second org's user | 404 |

### I. Edit (`PATCH /candidates/{application_id}`)

| ID | Case | Steps | Expected |
|---|---|---|---|
| I1 | Change details | `{current_role:"Lead", city:"Mumbai"}` | 200 with new values; audit event `direct_candidate.updated` with field **names** only |
| I2 | Replace skills | `skills:[{name:"Go"}]` | Only `Go` |
| I3 | Clear optional | `{notice_period:null, found_via:null}` | Both null |
| I4 | Null not allowed | `{name:null}` | 422 |
| I5 | Change job before steps | Person at `applied`, no attempt: new active `job_id` | 200, job changed, `match_status` back to `waiting` and then matched against the new job's skills |
| I6 | Change job too late | Stage `test`/`interview`, or any attempt | 409 "The job can change only before any test or interview starts." |
| I7 | Change to a closed job | Closed `job_id` | 422 `body.job_id` |
| I8 | Email taken | Email of another candidate in the org | 409 "Another candidate already has this email." |
| I9 | Email changed | A new unused email | 200; `candidate.email` updated (FE then asks HR to send the invite again) |
| I10 | Campaign person | `PATCH` on a campaign application | 409 "This candidate came through a campaign…" |
| I11 | Band and years | Years 3.0 (`2_to_4`), change band to `5_plus` | `experience_years` becomes null |

### J. One application in progress (campaign side)

| ID | Case | Steps | Expected |
|---|---|---|---|
| J1 | Second job, same campaign | Public apply for job 1, then job 2 of the same campaign | Second: "check your email" answer, no second application, a new personal link |
| J2 | In progress as direct | Direct person applies on a public link | Same "check your email" answer; no application and **no** link email |
| J3 | HR list upload | Campaign `uploads` with someone in progress elsewhere | Row problem "Already in this campaign, or has another application in progress" |
| J4 | Upload race | Add a person directly between `uploads` check and confirm | Confirm gives 409; nobody from the list is added |
| J5 | After a decision | Reject in campaign A; apply in campaign B | Accepted |
| J6 | Database guard | Try to insert a second active application by hand (staging) | Unique index `uq_application_active_candidate` refuses it |

### K. Modules that need a campaign

| ID | Case | Steps | Expected |
|---|---|---|---|
| K1 | Message preview | `/applications/{id}/message-preview` for a direct person | 409 "This person was added without a campaign…" |
| K2 | Personal link | `/applications/{id}/personal-link` | 409, same message |
| K3 | Campaign report | `GET /applications/{id}` (reports) | 404, not 500 |
| K4 | Decision | `POST /applications/{id}/decisions` | 404, not 500 |
| K5 | Campaign flows unchanged | Run the usual campaign flow (apply, test, decision) | Works as before |

## 4. Points to confirm in review

1. **Job permissions:** the job endpoints use `campaigns.*` permissions; there is no `jobs.*` permission yet.
2. **Draft jobs:** a draft job is refused with the "closed" message.
3. **Personal data:** resume reading sends the resume, with its personal details, to OpenAI (`store=False`). The skill match still removes personal details.
4. **Unsaved readings:** a resume that is read but never saved keeps its file in storage.
5. **Closing a shared job:** closing a job from `/jobs` also affects campaigns that use it.
6. **Fransi's code:** `_ensure_candidates` (new optional argument `candidate_type`), `read_resume` in candidates, the guards in messages and the application indexes.
7. **Not built yet:** the invite and the `Invited`/`Completed` statuses, and steps for direct people (Phase 4).
