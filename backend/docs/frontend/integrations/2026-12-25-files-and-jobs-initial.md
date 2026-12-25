# Files and background jobs: initial note

- **Date:** 2026-12-25
- **Status:** implemented on `feat/api-foundation`; not deployed yet; checked by reading the code only, not run
- **Base path:** `<API_ORIGIN>/api/v1`
- **OpenAPI tags:** `files`, `background jobs`
- **Login, cookies, refresh and the `Origin` rule:** see the [login note](2026-12-25-auth-initial.md)

## Endpoints

| Method and path | Operation ID | Permission | Sends | `data` |
|---|---|---|---|---|
| `POST /files` | `upload_file` | `job_description`: `campaigns.create` or `campaigns.update`. `resume`: `candidates.create` or `candidates.update` | `multipart/form-data` with `kind` and `file` | File (201) |
| `GET /files/{file_id}/link` | `get_file_link` | `job_description`: `campaigns.read`. `resume`: `candidates.read` | none | `url`, `expires_at` |
| `GET /background-jobs/{job_id}` | `get_background_job` | Any active member of the organisation | none | Background job |

A platform admin has no organisation, so these APIs give 403.

## Upload a file

- Only PDF and DOCX, up to 10 MB. The name and the content must both match, so a renamed file is refused.
- Send a `FormData` object, and do not set the `Content-Type` header yourself: the browser adds it with the right boundary.
- Keep the returned `id`, and send it to the API that needs the file.

```json
{
  "status_code": 201,
  "message": "File uploaded successfully.",
  "data": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "kind": "resume",
    "filename": "example-resume.pdf",
    "mime_type": "application/pdf",
    "size": 184320,
    "created_at": "2026-12-25T10:00:00Z"
  }
}
```

## Download a file

Ask for a link when the person clicks, then open `data.url`. It works for 5 minutes and always downloads the file. Do not save the link.

## Follow a background job

APIs that start slow work will answer 202 with `job_id` and `status`. No API starts a job yet: jobs, candidates and templates will.

```json
{
  "status_code": 200,
  "message": "Background job fetched successfully.",
  "data": {
    "id": "6fa459ea-ee8a-4ca4-894e-db77e160355e",
    "kind": "resume_match",
    "subject_type": "application",
    "subject_id": "16fd2706-8baf-433b-82eb-8c7fada847da",
    "status": "running",
    "error_code": "",
    "created_at": "2026-12-25T10:00:00Z",
    "started_at": "2026-12-25T10:00:02Z",
    "finished_at": null
  }
}
```

| Status | What to show |
|---|---|
| `queued`, `running` | A loading state. Ask again every 3 seconds. A job can go back to `queued` before another try |
| `done` | Stop asking, and load the result from the module's own API |
| `failed` | Stop asking, and show an error with a retry button. `error_code` is a short code, not text for the user |

## Errors

| Status | When |
|---|---|
| 401 | Not logged in, or the session ended |
| 403 | No permission for this kind of file, account not active, or wrong origin |
| 404 | The file or job is not in this organisation |
| 413 | The file is larger than 10 MB |
| 415 | Not a real PDF or DOCX file |
| 422 | `kind` or `file` is missing or not valid |
| 503 | File storage is not set up or not available |

## Known limits

- There is no API to delete a file or cancel a job yet.
- Files are not scanned for viruses.
- Logo upload is not included.
