# Campaign flow: change 18, adding people from their resumes

- **Date:** 2026-12-26
- **Status:** implemented on `develop`; not deployed; static checks only, not run
- **Migration and environment variables:** none
- **Breaking changes:** none. `POST /campaigns/{id}/resumes`, `/uploads`, `/uploads/confirm`, `/candidates` and `/candidates/bulk` work as before

"Upload resumes" could only attach files to people who were already in the campaign, found by a file name such as `person@mail.example.pdf`. In an empty campaign every file failed. Now the resumes are read, HR checks them, and each person joins the campaign as a `CAMPAIGN` candidate.

## The flow

1. `POST /resume-readings` for each file: `file`, PDF or DOCX, up to 10 MB, any name. Keep `reading_id`.
2. `GET /resume-readings?ids=a&ids=b` until no `status` is `waiting`, 50 at most. `GET /resume-readings/{id}/preview` shows the file.
3. HR checks the details. With `unreadable` or `failed` HR types them; the file can still be used.
4. `POST /campaigns/{campaign_id}/candidates/from-resumes`.

## Changed: `fields` of a reading

| New field | Type | Notes |
|---|---|---|
| `degree` | text | Empty when not written |
| `graduation_year` | number or null | |
| `marks_percent` | number or null | Only when written as a percentage, never from a CGPA |

They are for "Who can apply". The page for normal candidates can ignore them.

## New: `POST /campaigns/{campaign_id}/candidates/from-resumes`

Operation `add_campaign_candidates_from_resumes`. Requires `candidates.create`, and a campaign that the user can see.

```json
{
  "job_id": "...",
  "items": [
    {
      "reading_id": "...",
      "name": "Asha Verma",
      "email": "asha@example.com",
      "phone": "",
      "degree": "B.Tech",
      "graduation_year": 2026,
      "marks_percent": 78.5,
      "experience_years": 1.5,
      "location": "Ahmedabad",
      "attach_to_existing": false
    }
  ]
}
```

- 1 to 50 `items`. Only `reading_id`, `name` and `email` are required. `location` is the `city` of the reading.
- `job_id` can be left out when the campaign has one active job.

`200` with `data`:

```json
{
  "items": [
    {
      "index": 0,
      "status": "added",
      "application_id": "...",
      "has_resume": true,
      "problem": ""
    }
  ],
  "added": 1,
  "attached": 0,
  "not_added": 0
}
```

| `status` | Meaning | Show |
|---|---|---|
| `added` | New in the campaign. The email with the personal link is queued | Added |
| `attached` | The file is now the resume of someone already there. No email, and their details and position stay | Resume attached |
| `already_in_campaign` | Nothing was saved | "Attach resume to this person". With `has_resume`, warn that it replaces the resume for good. Send the item again with `attach_to_existing: true` |
| `refused` | Nothing was saved | `problem`. When the person is in progress for another job, `application_id` is that application |

**The answer is 200 even if nobody was added, so read every item.** A second item for the same person is `refused`, or `already_in_campaign` without `attach_to_existing`.

| Error | When |
|---|---|
| 403 | No permission |
| 404 | The campaign was not found |
| 409 | The campaign is not published, or its closing date has passed. Show `message` |
| 422 | Validation failed, or the job is not chosen or not in the campaign. Nobody was added. `data.errors` names the field, such as `body.items.2.email` |

## To do in the frontend

- **Do not use `POST /candidates/bulk` for a campaign**: it makes `NORMAL` candidates.
- Position: with one active job show its title as text, with several one choice for the whole upload, with none the note that is there now. The same in "Add a list" and "Add a person".
- Replace `campaignPeople/components/uploadResumes.tsx` with this flow, and its text in `campaignPeopleSection.tsx` about naming files after an email. `campaignOps/components/upload/resumesUpload.tsx` has the old flow too.
- Say before adding that every new person gets an email, and that the first person of a position locks its skills and rounds.
- No consent checkbox: the person accepts the data notice on their own page.
- Not part of this API: `lib/importFile/readXlsx.ts` reads an Excel cell that shows `78.5%` as `0.785`, so 0.79% is saved. Return `78.5%` for cells with a percentage format; the API accepts the sign.
