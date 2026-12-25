# Jobs and candidates without a campaign: change 01, an AI interview

- **Date:** 2026-12-25
- **Status:** implemented on `feat/voice-interview-rounds`; not merged or deployed; static checks only, not run
- **Changes:** [initial note](2026-12-25-direct-candidates-initial.md)
- **Before use:** run `alembic upgrade head`

`POST /candidates/{application_id}/interview` (`prepare_direct_interview`, `candidates.update`) with `{"template_id": "lateral"}` returns the candidate as in `GET /candidates/{application_id}`.

| Before | Now |
|---|---|
| `NORMAL` candidates could not be interviewed | HR chooses a template, then sets a time with `POST /applications/{application_id}/decisions` |
| | New `has_interview` in the list and the profile |
| `can_change_job` was true until the first attempt | Also false once an interview is prepared |

- `campaign` stays null for these people, and they do not appear in campaign lists or analytics.
- Without a template, HR can send a [voice invitation](2026-12-25-voice-interview-initial.md) directly. It gives an assessment but no marks. Use one way for each person
- 409: has an interview or an open voice invitation, is decided, or came through a campaign. 422: the template has no AI interview.
- **Breaking changes:** none
