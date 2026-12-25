# People added without a campaign: rules

Code: `src/direct_candidates`, `src/jobs` (job endpoints and job skills).

## The model

- A **job** is the vacancy. A **campaign** is an optional drive with a public link, which can hire for several jobs.
- A **candidate** is one person in one organisation, found by email. Never shared across organisations.
- An **application** is job + candidate, with an optional campaign. With a campaign its `type` is `CAMPAIGN`; without one it is `NORMAL`, added by HR, from resumes or from a list.
- A person has **one application in progress in the organisation**, across all channels. Selected, rejected and withdrawn ones do not count. HR sees "Already in progress for <job>"; the public apply page answers the same as for anyone else, so it reveals nothing.

## Adding people

1. Optional: `POST /resume-readings` saves the file and reads it in the background (`read_resume` job). Text is read locally first (PDF with text, DOCX). Only a PDF without text, a scanned one, is sent to the AI as a file. Email, phone and links are found in the text without AI and win over the AI's answer. The model is `EXTRACTION_OPEN_AI_MODEL`, or `OPEN_AI_MODEL` when empty. With `AI_PROVIDER=demo` only the name and contacts are filled, and `is_simulated` is true.
2. HR checks the form and saves (`POST /candidates` or `/candidates/bulk`). A resume or a LinkedIn/portfolio link, one skill and consent are required. The resume file of the reading becomes the application's resume, and its match with the **job's own skills** (`job_skill`) starts.
3. Several resumes for one job: each is read as in step 1, `GET /resume-readings?ids=…` refreshes them together, and `GET /resume-readings/{id}/preview` shows the file: a PDF as a link that opens in the browser for 5 minutes, a DOCX as its text. Download links elsewhere still always download. `POST /candidates/bulk` saves them, and reports a reason for each one not added.
4. A list (`/candidates/imports/check` then `/confirm`) names the job of each row by title. Of two jobs with one title, the newest active one is used. Only name, email and job are required.

By default nothing is sent. `POST /candidates` can do two more things, in the same transaction:

- `interview` creates the [voice invitation](voice-interviews.md). When that is refused, the person is not added.
- `send_email` sends one email: `added_direct`, or the email of the invitation. Several people at once and lists never send one.

## Rules

- A new direct application starts at `applied`, with no rules to meet (`rule_result = met`).
- Extra details live in `application_profile` (role, company, band, notice period, how they found you, links, skills with `from_resume`, private team note, consent).
- The job can change only for `NORMAL`, at `applied`, before any attempt. The resume is then matched again against the new job's skills.
- A new email changes the person (`candidate.email`), so the invite must be sent again.
- A job's details lock once a campaign uses it or someone applied; status, openings and skills can always change from `PATCH /jobs/{job_id}`.

## An AI interview for `NORMAL`

`POST /candidates/{application_id}/interview` copies the first AI interview of a template, with its skills and questions (`templates/service.prepare_direct_interview`).

- It is kept in a hidden, published campaign (`campaign.is_direct`), so rounds, the portal, messages and reports work without special cases. Lists, analytics and job counts leave these campaigns out.
- People of the same job and template share it, so they can be compared. The person who chooses the template approves it, and it is locked at once.
- The application stays `NORMAL` and gets `campaign_id` and `campaign_job_id`. Its job can no longer change.
- The next step is `move_forward` with an interview time. This sends the invite.
- Before this, a `NORMAL` application has no steps, and messages with a personal link give 409. The emails about a voice invitation work.
- There is a second way: a [voice invitation](voice-interviews.md) without a template. It asks about the job's skills and gives an assessment, but no marks. Someone who has one of these cannot also get an interview from a template.

## Known limits

- A resume read but never saved keeps its file in storage.
- History records IDs and field names only, never personal values.
