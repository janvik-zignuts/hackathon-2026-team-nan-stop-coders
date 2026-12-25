# Voice interviews: change 02, reading the link and the code again

- **Date:** 2026-12-26
- **Status:** implemented on `BE/feat/session-proctoring`; not committed, merged or deployed
- **Changes:** [initial note](2026-12-25-voice-interview-initial.md)

| Endpoint | Before | Now |
|---|---|---|
| `GET /applications/{id}/voice-invitation/link` | Did not exist | Returns the `url` and `code` of the current invitation again, as often as needed |
| `POST /applications/{id}/voice-invitation` | The only time the link and the code were shown | Same answer. Only `message` has a new text |

## `GET /api/v1/applications/{application_id}/voice-invitation/link`

- **Operation:** `get_voice_invitation_link`, tag `voice interview results`
- **Access:** login cookie and `candidates.update`. `candidates.read` or `candidates.review` alone gives 403, because whoever has the link can take the interview. Another organisation's application gives 404.
- **Caching:** the answer has `Cache-Control: no-store`. Do not keep it in browser storage, logs or analytics.

```json
{
  "status_code": 200,
  "message": "Interview link checked successfully.",
  "data": {
    "link": {"url": "https://<frontend>/interview/<token>", "code": "ABC234"},
    "unavailable_reason": null
  }
}
```

When there is no link to show, the status is still 200, `link` is `null` and `unavailable_reason` is set:

| `unavailable_reason` | Meaning | Suggested screen |
|---|---|---|
| `none` | Never invited, or withdrawn | Offer to create an invitation |
| `closed` | The interview finished or stopped, or its time has passed | Say that the link no longer applies |
| `not_recoverable` | Made before this change, or `SECRET_KEY` changed. The invitation is active and was not withdrawn | Offer a new invitation, and warn that the old link stops working |

After a change of `SECRET_KEY`, an old link still opens but an old code does not, because codes are hashed with that key.

- **Frontend changes:** optional. Add "Show link" or "Copy link" for people with `candidates.update`. Call it when they click, not while polling
- **Breaking changes:** none
- **Migration and new settings:** none
