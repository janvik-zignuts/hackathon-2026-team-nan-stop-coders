# People added without a campaign: rules

Code: `src/direct_candidates`, `src/jobs` (job endpoints and job skills).

## The model

- A **job** is the vacancy. A **campaign** is an optional drive with a public link, which can hire for several jobs.
- A **candidate** is one person in one organisation, found by email. Never shared across organisations.
- An **application** is job + candidate, with an optional campaign. With a campaign its `type` is `CAMPAIGN`; without one it is `NORMAL`, added by HR, from resumes or from a list.
- A person has **one application in progress in the organisation**, across all channels. Selected, rejected and withdrawn ones do not count. HR sees "Already in progress for <job>"; the public apply page answers the same as for anyone else, so it reveals nothing.

## Adding people

1. Optional: `POST /resume-readings` saves the file and reads it in the background (`read_resume` job). Text is read locally first (PDF with text, DOCX). Only a PDF without text, a scanned one, is sent to the AI as a file. Email, phone and links are found in the text without AI and win over the AI's answer. The model is `EXTRACTION_OPEN_AI_MODEL`, or `OPEN_AI_MODEL` when empty. With `AI_PROVIDER=demo` only the name and contacts are filled, and `is_simulated` is true.
2. HR checks the form and saves (`POST /candidates` or `/candidates/bulk`). A resume or a LinkedIn/portfolio link, one skill and consent are required. The resume file of the reading becomes the application's resume, and its match starts: with the skills of the job's hiring setup when that is ready, and otherwise with the **job's own skills** (`job_skill`).
3. Several resumes for one job: each is read as in step 1, `GET /resume-readings?ids=…` refreshes them together, and `GET /resume-readings/{id}/preview` shows the file: a PDF as a link that opens in the browser for 5 minutes, a DOCX as its text. Download links elsewhere still always download. `POST /candidates/bulk` saves them, and reports a reason for each one not added.
4. A list (`/candidates/imports/check` then `/confirm`) names the job of each row by title. Of two jobs with one title, the newest active one is used. Only name, email and job are required.

**Resumes for a campaign** use step 1 too, and then `POST /campaigns/{campaign_id}/candidates/from-resumes`. Those people are `CAMPAIGN`, not `NORMAL`: nothing else on this page applies to them, see [campaign-flow.md](campaign-flow.md). The degree, graduation year and marks of a reading are only for the rules of a campaign.

By default nothing is sent. `POST /candidates` with `send_email` sends one email (`added_direct`). Several people at once and lists never send one. The email about a round goes out when HR moves the person forward.

## Rules

- A new direct application starts at `applied`, with no rules to meet (`rule_result = met`).
- Extra details live in `application_profile` (role, company, band, notice period, how they found you, links, skills with `from_resume`, private team note, consent).
- The job can change only for `NORMAL`, at `applied`, before any attempt. The person joins the new job's setup when it is ready, and otherwise waits. The resume is matched again.
- A new email changes the person (`candidate.email`), so the invite must be sent again.
- A job's details, except its title, lock at the first application or invite, in any campaign. A campaign that only uses the job does not lock them. People who only wait for the hiring setup do not count, so HR can still complete the description; status, openings and skills can always change from `PATCH /jobs/{job_id}`.

## The hiring setup of a job

It has two uses: people added directly take it, and **campaigns get a copy of it** (see [campaign-flow.md](campaign-flow.md)). The copies are independent, so its lock does not touch them.

People added without a campaign take the skills and rounds of the job's own **hiring setup**. It is a hidden campaign (`campaign.is_direct`), so rounds, the portal, messages, bulk decisions and reports work without special cases. Lists, analytics and campaign counts leave it out; the home actions include its people.

- `GET /jobs/{job_id}/setup` reads its state, `POST` makes an empty draft or returns the one that exists. A lock on the job row keeps it to one. HR fills it with the `/campaigns/{campaign_id}/...` endpoints, starting with the AI's skills.
- Saving its skills also saves them as the skills of the job (`job_skill`), which waiting people are matched with.
- It has no link, dates, rules, own name or other jobs. Its name follows the job's title, because emails use it. The upload of a campaign list is refused.
- **Finalising opens it** (`published`). `publish` answers 409. A round that cannot run on Verviq, such as a group discussion, blocks finalising.
- Everyone who waits then joins (`attach_waiting`): `NORMAL`, in progress, no campaign, and no older voice interview of their own. They stay at `applied`, their resume is matched again with the setup's skills, and nobody gets an email. HR then moves them forward, also many at once with `POST /campaigns/{campaign_id}/applications/bulk`.
- Someone who is added later joins at once, also while the setup is paused.
- The first person who joins locks the setup. Until then it can be reopened, which makes it a draft again.
- A closed setup is over: people in it stay there, and `POST` makes a new one for the job.
- One application for each person in a setup, also a closed one. Adding them again gives 409 with `data.reason = already_took_part`, or a problem on their row.

Locks are always taken in the order job, then campaign. Adding a person holds a shared lock on the job, and finalising an exclusive one, so nobody is missed in between.

### Older template interviews

Before December 26, 2026 a person could get the interview of a template. Those hidden campaigns still work. They are told apart by `source_template_id` or `source_template_code` on `campaign_job`, which a hiring setup never has. The job of those people cannot change.

## Known limits

- A resume read but never saved keeps its file in storage.
- History records IDs and field names only, never personal values.
