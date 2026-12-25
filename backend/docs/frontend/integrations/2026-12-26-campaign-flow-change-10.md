# Campaign flow: change 10, files for a work task

- **Date:** 2026-12-26
- **Status:** implemented on `feat/run-all-rounds`; not merged or deployed. Reading Excel files and preparing pictures was tried with made-up files. The APIs, the worker and the AI request with a picture were not run
- **Changes:** [change 09](2026-12-26-campaign-flow-change-09.md)
- **Before use:** `pip install -r requirements.txt`, `alembic upgrade head`, then restart the API and the worker
- **Environment variables:** none new

HR can give files with a work task, and AI now reads Excel files and looks at pictures. Paths start with `/api/v1`.

| API | Permission | Change |
|---|---|---|
| `POST /files` | `campaigns.create` or `campaigns.update` | New kind `task_file`: PDF, DOCX, XLSX, CSV, PNG, JPG or WEBP, up to 10 MB |
| `GET /files/{file_id}/link` | `campaigns.read` | Also for a `task_file` |
| `PUT /rounds/{step_id}/content` | `campaigns.update` | Work task: new `attachments`, up to 5 |
| `GET /candidate/attempts/{attempt_id}/work-task` | Candidate session | New `attachments`. Empty after submitting |
| `GET /candidate/attempts/{attempt_id}/attachments/{file_id}/link` (`get_task_attachment_link`) | Candidate session | New: a download link for 5 minutes |

Only `id` counts when saving. The server fills in the rest:

```json
"attachments": [
  {"id": "…", "filename": "customers.csv", "mime_type": "text/csv", "size": 2048}
]
```

| Error | Meaning |
|---|---|
| 404 on the link | Not a file of this task |
| 409 on the link | Submitted, or the time is over |
| 415 on `POST /files` | Not an accepted type, or the content does not fit the name |
| 422 on `content.attachments.{n}.id` | The file was not found, or has another kind |

## Behaviour to know

- For HR: upload the file, add its `id` to `attachments`, and save the content. The round must then be approved again.
- New content by AI keeps the files, and the brief says how to use them. So add the files first, then ask AI.
- The candidate downloads each file with its own link. Ask for a new link on every click.
- A mark that comes from a picture has no quote. Its reason starts with `Picture 1:`, in the order of `work.files` that are pictures.
- Links and scanned PDFs are still marked by a person.

## In the frontend

Still to build: the upload list in the work task setup, and the file list with download buttons on the candidate's screen.
