# AI interviewers and discussion topics

- **Date:** 2026-12-25
- **Status:** written on `feat/api-billing-admin-analytics`; not merged or deployed; endpoints called on a local server on 2026-12-25
- **Base path:** `/api/v1/platform`. Platform admin only

All organisations share both lists. **Nothing uses them yet:** the interview has no AI interviewer, and group discussions do not exist. Say so on both pages.

## AI interviewers

| API | Does |
|---|---|
| `GET /ai-interviewers` | `items`, each with `draft` and `published` |
| `POST /ai-interviewers` | Adds a draft |
| `PATCH /ai-interviewers/{id}` | Changes the draft. Send only what changes; null is refused |
| `POST /ai-interviewers/{id}/publish` | Puts the draft in use. 409 without changes |
| `DELETE /ai-interviewers/{id}` | Hides it |

- `draft` and `published` have `name`, `role` (`hr`, `domain`, `manager`), `voice` (`warm`, `clear`, `calm`, `lively`), `language` (`en-IN`, `hi-IN`) and `instructions` (10 to 5,000 characters).
- `published` is null when it was never published. `has_changes` shows the Publish button.
- There is no voice to listen to yet, so a preview can only show the text.

## Discussion topics

| API | Does |
|---|---|
| `GET /discussion-topics` | Filters: `field`, `level`, `search`, `page`, `page_size` |
| `POST /discussion-topics` | `title`, optional `description`, `field`, `level`, `minutes` |
| `PATCH /discussion-topics/{id}` | Send only what changes |
| `DELETE /discussion-topics/{id}` | Hides it |

- `field`: `it`, `management`, `law`, `commerce`, `marketing_sales`, `design`, `engineering`, `education`, `healthcare`, or null for every field.
- `level`: `easy`, `medium`, `hard`. `minutes`: 5 to 60, 15 by default.
- 409 when another topic has the same title.
