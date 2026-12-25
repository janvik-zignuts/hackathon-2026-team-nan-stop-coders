---
name: fastapi-project-structure
description: Use when creating, extending, refactoring or reviewing any FastAPI code, including adding an endpoint, model, schema, service, integration or feature, so every module follows the same domain-based folder structure.
---

# FastAPI project structure

The project uses one domain-based structure. Several developers work in parallel, so a module that looks different costs everyone time.

Based on: https://medium.com/@amirm.lavasani/how-to-structure-your-fastapi-projects-0219a6600a8f

## Workflow

1. Read the "Project structure" section in `AGENTS.md`, then inspect the tree.
2. **Open the reference module** named there, and copy its file roles, naming and patterns. If none is named, use the most complete existing module. If there is no module yet, follow the tree below and record the first complete module as the reference.
3. Place each file using the placement table before writing code.
4. Run the static check after the change. Fix violations you introduced; report older ones without moving them.

Do not introduce a different structure for one module. If existing code does not follow this layout, tell the developer and restructure only when asked.

## Layout

```
project/
├── alembic/                 # migrations
├── scripts/
│   └── seed.py              # idempotent seed for roles, permissions, master data
├── src/
│   ├── auth/                # one package per domain
│   │   ├── __init__.py
│   │   ├── router.py        # all endpoints of the domain
│   │   ├── schemas.py       # Pydantic models
│   │   ├── models.py        # database models
│   │   ├── dependencies.py  # router dependencies
│   │   ├── config.py        # domain settings
│   │   ├── constants.py     # constants, messages, statuses
│   │   ├── exceptions.py    # e.g. CandidateNotFound
│   │   ├── service.py       # business logic and queries
│   │   ├── tasks.py         # background worker jobs
│   │   └── utils.py         # non-business helpers
│   ├── twilio/              # one package per external service, no router
│   │   ├── client.py        # the only place that calls the provider
│   │   ├── schemas.py
│   │   ├── config.py
│   │   ├── constants.py
│   │   └── exceptions.py
│   ├── config.py            # global settings
│   ├── constants.py         # shared messages and statuses
│   ├── schemas.py           # shared response schemas
│   ├── models.py            # common base with ID and audit fields
│   ├── exceptions.py        # shared exceptions and handlers
│   ├── pagination.py
│   ├── database.py          # connection and session
│   └── main.py              # creates the app, includes routers
├── templates/
├── .env                     # never committed
├── .env.example             # every variable name, no real values
├── .gitignore
├── logging.ini
└── alembic.ini
```

Create only the files a domain needs. Do not add empty placeholders (apart from `__init__.py`), extra layers such as repositories or managers, or helper files for a single use.

Keep one dependency system for the whole project, with locked versions: either `requirements/` or `pyproject.toml` with a lockfile, not both. Use the one that already exists.

A `tests/` folder is created only when the developer asks for tests. It then has one folder per domain.

### Imports between domains

Import another domain's module explicitly and alias it, because every domain has files with the same names. Within the same domain, no alias is needed:

```python
from src.auth import constants as auth_constants
from src.notifications import service as notification_service
```

## Placement

| Code | File |
|---|---|
| Endpoint | `src/<domain>/router.py` |
| Request or response model | `src/<domain>/schemas.py` |
| Shared response schema | `src/schemas.py` |
| Database table | `src/<domain>/models.py` |
| Business logic and queries | `src/<domain>/service.py` |
| `Depends()` function | `src/<domain>/dependencies.py` |
| AI, Twilio, email or other provider call | `src/<service>/client.py` |
| Background job | `src/<domain>/tasks.py` |
| Message, status, constant | `src/<domain>/constants.py`, or `src/constants.py` if shared |
| Custom exception | `src/<domain>/exceptions.py`, or `src/exceptions.py` if shared |
| Setting | `src/<domain>/config.py`, or `src/config.py` if global. Also add it to `.env.example` |
| Default roles, permissions, master data | `scripts/seed.py` |
| Generic helper | `src/<domain>/utils.py` |

Routers accept the request, call a service and return the response. Business logic, queries and provider calls do not belong in them.

Move code to a shared `src/` file only when two or more domains use it.

## Adding a feature

1. Check whether an existing domain, API or service already covers it. Create a new domain only if it has its own data or rules.
2. Add models, schemas, service, dependencies, then the router.
3. Include the router in `main.py`, under the versioned prefix.
4. Add a migration if a model changed.
5. Run the static check.

## Static check

Run from the project root. It only searches files and does not run the application. No output means no violations found. Judge each hit, and read the diff for business logic left in routers, which this cannot detect. Extra names the developer approved are recorded under "Approved exceptions" in `AGENTS.md`.

```bash
# Files whose name is not a known role
find src -mindepth 2 -name '*.py' -not -path '*/__pycache__/*' | grep -vE '/(__init__|router|schemas|models|dependencies|config|constants|exceptions|service|tasks|utils|client)\.py$'
# Endpoints outside router.py or main.py
grep -rnE '@(app|[a-z_]*router)\.(get|post|put|patch|delete|websocket)\(' src --include='*.py' | grep -vE '^[^:]*/(router|main)\.py:'
# Cross-domain imports without an alias
grep -rnE '^\s*from src\.[a-z0-9_]+ import (service|constants|dependencies|schemas|models|exceptions|utils|config|client)\b' src --include='*.py' | grep -v ' as ' | grep -vE '^src/([a-z0-9_]+)/[^:]*:[0-9]+:\s*from src\.\1 import'
# Routers that call a provider client or build queries directly
grep -rnE 'import .*(client|select|httpx|requests)\b|from src\.[a-z0-9_]+\.client' src --include='router.py'
```
