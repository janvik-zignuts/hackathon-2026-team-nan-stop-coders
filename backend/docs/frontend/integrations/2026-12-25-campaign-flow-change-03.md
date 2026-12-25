# Campaign flow: change 03, one application in progress per person

- **Date:** 2026-12-25
- **Status:** implemented on `feat/candidate-onboard`; not merged or deployed; static checks only, not run
- **Changes:** [change 02](2026-12-25-campaign-flow-change-02.md)
- **Breaking changes:** no field changes; behaviour below. Run `alembic upgrade head` first.
- **New endpoints:** none here; see [direct candidates](2026-12-25-direct-candidates-initial.md)

## Before and after

| Before | Now |
|---|---|
| A person could apply once for each job of a campaign | Once per campaign, for one job |
| Nothing stopped one person being in progress in two places | One application in progress per person in the organisation, from any channel (campaigns and added directly). Selected, rejected and withdrawn ones do not count |
| Row problem `Already in this campaign` | `Already in this campaign, or has another application in progress` |

## What the frontend sees

- `POST /campaigns/{campaign_id}/uploads` and `/uploads/confirm`: such people come back with the problem above.
- `/uploads/confirm` can now give **409** when someone in the list was added elsewhere at the same moment. Nobody is added; check the list again and confirm.
- Public apply page: no change in the answer. Someone already in progress elsewhere gets the same "check your email" answer, so nothing is revealed. Only someone already in this campaign gets a new link.
- `GET /applications/{application_id}/resume` now also works for people added without a campaign.
- Message preview and personal link give 409 for people added without a campaign.
