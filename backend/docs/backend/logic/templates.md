# Job templates, duplicate jobs and campaign copies: removed

Removed on December 26, 2026. Every campaign and every job starts empty, and AI suggests its skills and rounds.

- `src/templates` has only `models.py`. The table `job_template`, and `source_template_id` and `source_template_code` on `campaign_job`, stay for older rows. Nothing writes them.
- Interviews that were made from a template keep working: see [direct-candidates.md](direct-candidates.md).
- `GET /campaigns/templates` is deprecated and returns only `blank`. `campaign.template` stays, because the examples of `AI_PROVIDER=demo` use it.
- The module `templates` and its permissions stay in the seed, because organisations and the frontend's module list have it. New recruiter roles no longer get them.
- Saved questions are not templates, and stay.
