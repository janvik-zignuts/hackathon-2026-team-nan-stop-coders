# Campaign flow: change 01, several jobs in a campaign, candidate type and source

- **Date:** 2026-12-25
- **Status:** implemented on `feat/api-campaign-flow`; not deployed yet; static checks only, not run
- **Changes:** [initial note](2026-12-25-campaign-flow-initial.md)
- **Breaking changes:** yes, see below. Run `alembic upgrade head` first.
- **New endpoints:** none. Jobs are saved with the campaign.

## Breaking changes

| Before | Now |
|---|---|
| `job_description` in the campaign and in `setup` | `jobs[].description` |
| `openings` could be saved on the campaign | Read only: the total of all active jobs. Save `jobs[].openings` |
| `details.job_description` and `details.openings` on the apply page | `details.jobs[]`. `details.description` is about the campaign |
| `source` was `link` or `upload` | `source` uses the values below |
| `progress.sources` had `link` and `upload` | An object with every source value and its count |
| `job_name` on the candidate's page was the campaign name | It is the job title. `campaign_name` is new |
| An email could apply once for each campaign | Once for each job of a campaign |

## Save the jobs of a campaign

`PATCH /campaigns/{campaign_id}` accepts `jobs`, `description` and `registration_enabled`.

```json
{
  "updated_at": "2026-12-25T10:00:00Z",
  "jobs": [
    { "title": "React Developer", "description": "Build the web app...", "openings": 4,
      "employment_type": "full_time", "experience_min": 0, "experience_max": 1 },
    { "job_id": "5b0c...", "openings": 6, "status": "inactive" }
  ]
}
```

- `jobs` replaces the whole list, in this order. At most 20.
- Without `job_id`, a new job is created. Read the campaign from the answer and keep the new `job_id`, or the next save creates the job again.
- With `job_id`, send only what changed. The job can come from another campaign.
- `employment_type`: `full_time`, `part_time`, `contract`, `internship`.
- `status`: `active` or `inactive`. Nobody new can apply for an inactive job.
- `registration_enabled: false` closes the public link. The team can still add people.
- Each job in the answer has `can_edit`. When it is false, only `openings` and `status` can change.

| Refused with | When |
|---|---|
| 409 | Details change after someone applied for the job, or while another campaign uses it |
| 409 | A job is left out of the list, but someone applied for it here. Set it `inactive` instead |
| 422 | The job does not exist, is repeated, or is closed; or a published campaign would have no complete active job |

Publishing and AI suggestions need at least one active job, each with a title and a description of 40 characters or more. Skills, steps and questions belong to each job since [change 02](2026-12-25-campaign-flow-change-02.md).

## Choose a job

`job_id` can be left out while the campaign has one active job. Otherwise it is required, and a missing one gives 422.

| API | Where `job_id` goes |
|---|---|
| `POST /public/campaigns/{slug}/applications` | Form field. Take it from `details.jobs` |
| `POST /campaigns/{campaign_id}/uploads` and `/uploads/confirm` | Next to `rows`. The whole list is for one job |
| `POST /campaigns/{campaign_id}/resumes` | Optional form field. Needed for people who applied for several jobs |
| `GET /campaigns/{campaign_id}/applications` and `/board` | Optional filter |

`POST /public/links` sends one link for each job the person applied for.

## Type and source

| Value | Meaning |
|---|---|
| `NORMAL` | Added without a campaign. The API cannot create these yet |
| `CAMPAIGN` | Added through a campaign |

Sources: `HR_MANUAL`, `PUBLIC_LINK`, `CSV_IMPORT`, `REFERRAL`, `LINKEDIN`, `JOB_PORTAL`, `ATS_IMPORT`, `OTHER`.

- `type` and `source` describe the application. `candidate_type` and `candidate_source` describe how the person was first added, and later applications never change them.
- The apply page always saves `PUBLIC_LINK`.
- An upload saves `CSV_IMPORT`, unless a row has its own `source`. Send `HR_MANUAL` for one person added by hand. An unknown value gives the row a problem.

## Where the job is shown

| API | New fields |
|---|---|
| Campaign list | `jobs[]` with `job_id` and `title` |
| Campaign | `jobs[]` with all details |
| Campaign progress | `jobs[]` with `applied`. Counts are applications, so one person can count twice |
| Candidate list, board and profile | `job`, `type`. The list has new filters `job_id`, `source`, `candidate_type` and `candidate_source` |
| CSV export | `job`, `type`, `candidate_type`, `candidate_source` |
| Home actions and deletion requests | `job_title` |
