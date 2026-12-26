# Files, background jobs and AI: how to use them in a module

These parts are shared by jobs, candidates and templates. Reuse them; do not call Backblaze or OpenAI in another way.

## Run the worker

The API only saves a job. A second process runs it:

```bash
python -m scripts.worker
```

It uses the same `.env` as the API. A hosted backend needs it as a second service, from the same Docker image with this start command. No Redis or Celery is used: the jobs are rows in `background_job`.

## Use an uploaded file

1. The frontend calls `POST /files` and gets a file `id`.
2. Your API receives that ID. Check it with `get_file(session, organisation_id, file_id)` from `src/files/service.py`, and check that `kind` is the one you expect.
3. In the job, read the bytes with `download(file.storage_key)` from `src/storage/client.py`, after closing the database session.

Reading the text out of a PDF or DOCX is not included.

## Add a background job

1. In your router, check the permission. In your service, call `add_job(...)` from `src/background_jobs/service.py`, then commit once. The same work is never queued twice while it is unfinished.
2. Return 202 with `JobQueued(job_id=job.id, status=job.status)`.
3. Write the work as one function in your `tasks.py`. It receives the job.
4. Add one line to `HANDLERS` in `scripts/worker.py`, such as `"resume_match": candidate_tasks.match_resume`. Import your module's models there too if other tables link to them.

Rules for the function:

- Open your own session, load the input, and close it before calling Backblaze or OpenAI. Save the result in a new session.
- Filter by `job.organisation_id`.
- It can run twice, so replace an earlier result instead of adding a second one.
- For a problem that a retry cannot fix, raise `JobFailedError("file_has_no_text")`. The code is shown to the frontend.
- When a candidate waits for the result, add the kind and its number of places to `LIVE_PLACES` in `scripts/worker.py`. These places are kept free, so the job never queues behind marking.
- It has 5 minutes. A failure that may pass is tried 3 times in total, after 30 and then 60 seconds.
- When a provider asks to wait, raise `JobFailedError(code, retry_after=...)`. The job runs again then, this try is not counted, and its place in the worker pauses too.

Emails to candidates have one place of their own, so they go out one after the other and never wait for AI work. Each has an idempotency key (the ID of the message), so another try after a timeout never sends it twice. When Brevo accepts no more emails, now or for today, the message stays `queued` and is sent later. After 3 days it is `failed`, and the team can send it again.

Every email has the same look, built in `src/email/utils.py` from the pieces in `src/email/constants.py`, and is sent as HTML and as plain text. A message to a candidate is saved and previewed as plain text, also after the team edited it. The email finds its parts in that text, so it always says the same:

| In the text | In the email |
|---|---|
| A first line such as `Hello Sana,` | Part of the big heading |
| Two or more lines together such as `From: ...` | The mint box |
| Lines that start with `- ` | Short lines with an icon |
| The personal link, or a meeting link under its standard line | A button, with the address below it |
| A last part such as `Kind regards,` and a name | The closing |

## Ask the AI

Call `generate(...)` from `src/ai/service.py`, only inside a job:

- `output_type` is a Pydantic model. The answer always has that shape, or `AIError` is raised.
- `instructions` is your own fixed text. Text from users or files goes only in `content`.
- `feature` and `prompt_version` are saved in `ai_usage_event` with the tokens and time. Change the version when you change the instructions.
- An answer that does not fit the shape is recorded with 0 tokens, although OpenAI charges for it.

## Error codes a job can show

| Code | Meaning |
|---|---|
| `timeout`, `worker_stopped`, `unexpected_error` | The job itself did not finish |
| `storage_not_configured`, `storage_file_missing`, `storage_failed` | Backblaze |
| `ai_not_configured`, `ai_no_credit`, `ai_request_refused` | OpenAI setup: key, credit, or model name |
| `ai_timeout`, `ai_unavailable`, `ai_rate_limited` | OpenAI was busy or slow |
| `ai_answer_not_valid`, `ai_declined` | OpenAI gave no usable answer |

## Settings

`B2_ENDPOINT`, `B2_REGION`, `B2_KEY_ID`, `B2_APPLICATION_KEY`, `B2_BUCKET`, `OPEN_AI_API_KEY`, and optionally `OPEN_AI_MODEL` and `EXTRACTION_OPEN_AI_MODEL` (reading resumes and job descriptions, and the resume match; empty means `OPEN_AI_MODEL`). The bucket must be private.

Voice interviews add their own jobs and regular work: see [Voice interviews](logic/voice-interviews.md).
