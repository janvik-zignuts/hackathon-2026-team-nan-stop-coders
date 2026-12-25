# Candidates without a campaign: change 02, email and interview while adding

- **Date:** 2026-12-26
- **Status:** the backend is implemented on `feat/api-physical-interview`. It has not been run, tested, committed, merged or deployed
- **Verification:** contract read from the code and the generated OpenAPI schema. No request was sent
- **Changes:** [initial note](2026-12-25-direct-candidates-initial.md), [change 01](2026-12-25-direct-candidates-change-01.md)
- **See also:** [voice interviews, change 03](2026-12-26-voice-interview-change-03.md): headers, cookies, errors, types and the invitation fields

`POST /api/v1/candidates` (`add_direct_candidate`) can now email the person and schedule their interview in the same step. Without the two new fields it works as before.

**Access:** login cookie and `candidates.create`. With `interview`, also `candidates.update`, otherwise 403. The organisation comes from the login. No query parameters.

## 1. Request

| Field | Type | Required | Rule |
|---|---|---|---|
| `job_id` | UUID | Yes | An active job |
| `name` | text | Yes | 1 to 200 |
| `email` | text | Yes | Complete address, up to 200 |
| `experience_band` | `under_1`, `1_to_2`, `2_to_4`, `5_plus` | Yes | |
| `skills` | list | Yes | 1 to 40 of `{name, from_resume}`; `name` 1 to 120, each only once; `from_resume` default false |
| `consent` | `true` | Yes | The person agreed to share their details |
| `resume_reading_id` | UUID or null | One of these three | From `POST /resume-readings` |
| `linkedin_url`, `portfolio_url` | text | One of these three | Starts with `https://` or `http://`, up to 500 |
| `phone` | text | No | Up to 40 |
| `city`, `current_role`, `current_company` | text | No | Up to 200 each |
| `notice_period` | `now`, `15_days`, `30_days`, `60_days`, `90_days` or null | No | |
| `found_via` | `job_site`, `referral`, `campus`, `company_website`, `agency` or null | No | |
| `team_note` | text | No | Up to 2,000 |
| **`send_email`** | boolean | No | **New.** Default `false` |
| **`interview`** | object or null | No | **New.** Default null. The fields of `POST /applications/{id}/voice-invitation`, without `send_email` |

There is no campaign here, so `interview` needs `starts_at` and `ends_at`.

| `send_email` | `interview` | Result |
|---|---|---|
| false | null | Added, no email |
| true | null | Added. The email says that the company will send the details (`added_direct`) |
| true | given | Added and scheduled. One email with time and place (`voice_interview_in_person`), or time, link and code (`voice_interview_virtual`) |
| false | given | Added and scheduled, no email. The team tells the candidate |

```json
{
  "job_id": "2b6f0c1a-1111-4222-8333-444455556666",
  "name": "Sana Example",
  "email": "sana@example.com",
  "experience_band": "2_to_4",
  "skills": [{"name": "Python"}],
  "linkedin_url": "https://www.linkedin.com/in/example",
  "consent": true,
  "send_email": true,
  "interview": {
    "place": "in_person",
    "address": "4th floor, Ashram Road, Ahmedabad",
    "room_name": "Room 2",
    "starts_at": "2026-12-29T10:30:00+05:30",
    "ends_at": "2026-12-29T12:30:00+05:30",
    "time_zone": "Asia/Kolkata",
    "minutes": 30
  }
}
```

## 2. Answer, 201

The same candidate as before, with `email_queued` and `invitation` added:

```json
{
  "status_code": 201,
  "message": "Candidate added successfully.",
  "data": {
    "application_id": "a1b2c3d4-1111-4222-8333-444455556666",
    "candidate_id": "c1b2c3d4-1111-4222-8333-444455556666",
    "name": "Sana Example",
    "email": "sana@example.com",
    "type": "NORMAL",
    "source": "HR_MANUAL",
    "job": {"id": "2b6f0c1a-1111-4222-8333-444455556666", "name": "Backend Developer"},
    "campaign": null,
    "has_interview": false,
    "stage": "applied",
    "on_hold": false,
    "is_closed": false,
    "match_score": null,
    "created_at": "2026-12-26T09:00:00Z",
    "phone": "",
    "city": "",
    "experience_years": null,
    "experience_band": "2_to_4",
    "current_role": "",
    "current_company": "",
    "notice_period": null,
    "found_via": null,
    "linkedin_url": "https://www.linkedin.com/in/example",
    "portfolio_url": "",
    "skills": [{"name": "Python", "from_resume": false}],
    "team_note": "",
    "consent_confirmed_at": "2026-12-26T09:00:00Z",
    "has_resume": false,
    "match_status": null,
    "added_by": {"id": "d1b2c3d4-1111-4222-8333-444455556666", "name": "Example Recruiter"},
    "can_change_job": true,
    "email_queued": true,
    "invitation": {
      "invitation": {
        "id": "8c1f0f0e-3f0b-4a57-9c2e-1d2f3a4b5c6d",
        "state": "upcoming",
        "place": "in_person",
        "address": "4th floor, Ashram Road, Ahmedabad",
        "room_name": "Room 2",
        "code": "K7M2QP",
        "starts_at": "2026-12-29T05:00:00Z",
        "ends_at": "2026-12-29T07:00:00Z",
        "time_zone": "Asia/Kolkata",
        "minutes": 30,
        "recording_mode": "audio",
        "questions": [],
        "group_discussion": null,
        "proctoring": {"is_enabled": false, "settings": {"detectors": {"multiple_people": true, "phones": true, "laptops": true, "no_face": true, "face_not_visible": true, "head_turn": true, "gaze": true, "low_light": true}, "is_camera_required": true, "sensitivity": "medium", "is_scan_required": false, "scan_seconds": 20, "show_warnings": true, "snapshot_seconds": 60, "retention_days": 90}},
        "consented_at": null,
        "is_no_show": false
      },
      "url": "",
      "code": "K7M2QP",
      "email_queued": true
    }
  }
}
```

`invitation` is null when `interview` was null. The details are one level deeper: `data.invitation.invitation`.

## 3. Errors

**All or nothing:** when the interview is refused, the candidate is not added either and no email is sent. Keep the form and its values.

| Status | `data` | Show |
|---|---|---|
| 403 | `{}` | No permission. Hide the interview part without `candidates.update` |
| 404 | `{}` | The resume reading was not found. Upload again |
| 409 | `{"application_id": "…"}` | The person has an application in progress. Link to it |
| 409 | `{"reason": "…"}` | The interview is not possible: `times_required`, `wrong_order`, `too_long`, `no_skills`, `unknown_skill`, `too_many_interviewers`, `discussion_not_possible`, `proctoring_not_possible` and the others of [section 4.1](2026-12-26-voice-interview-change-03.md) |
| 409 | `{}` | The resume is still being read, or is already used |
| 422 | `{"errors": […]}` | Fields of the interview are named `body.interview.minutes`; a rule about several of them is `body.interview` |

Check `application_id` first, then `reason`, then show `message`.

## 4. Design

- After the candidate's details, a part "Interview": "Later" (default), "Online" or "At our office". The last two show the form of [section 5](2026-12-26-voice-interview-change-03.md).
- Checkbox "Email the candidate now". Its help text depends on the choice, see the table in section 1.
- The button says what happens: "Add candidate", or "Add and schedule".
- After success, "At our office" shows time, place and the code for the team. "Online" shows the link and the code.
- With `email_queued: false` and an interview: "Not emailed. Tell the candidate yourself."
- Disable the button while saving. A second request would answer with 409 `application_id`.

## 5. Unchanged

- `/candidates/bulk` and imports send no email and schedule nothing.
- Schedule or email later: `POST /applications/{id}/voice-invitation` and `POST /applications/{id}/voice-invitation/email`.
- **Breaking changes:** none.
