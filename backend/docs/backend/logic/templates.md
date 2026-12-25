# Job templates and duplicate jobs

Code: `src/templates`. A template holds the setup of **one job**: details, skills with weights and score guides, rounds of every kind, interviewers with the mix, and questions or content. It never holds candidates, dates, openings, rules, monitoring or approvals.

| Kind | Where it is | Can change |
|---|---|---|
| Ready-made: `campus`, `lateral`, `sales` | In the code, `templates/utils.py` | No |
| Saved by the organisation | `job_template` | Only its name |

## One way for all new jobs

`_build_setup` reads a job as a `TemplateSetup`. `_create_from_setup` makes a job from one. Saving a template uses the first, a job from a template the second, and "Duplicate job" both.

- The new job gets new IDs for everything, so later changes on one side never reach the other. There are no versions.
- `campaign_job.source_template_id` or `source_template_code` says where it came from.
- Nothing is approved, and test questions are drafts. `edited_at` and `content_edited_at` are set, so AI asks before it replaces anything.
- In a published campaign the job starts `inactive`.
- A job can be saved as a template only when each part is approved. It can be duplicated at any time.

## The interview of a template

For someone without a campaign, only the first AI interview is copied (`keep_interview`), and the weights are fitted to 100 again. See [direct-candidates.md](direct-candidates.md).

## Loading a saved template

`_load_setup` is the only reader. It checks the saved JSON with `TemplateSetup` each time. When the form changes in a way that old rows do not fit, raise `SCHEMA_VERSION` and convert the older version there. A row that does not fit gives 409 and not a half-made job.
