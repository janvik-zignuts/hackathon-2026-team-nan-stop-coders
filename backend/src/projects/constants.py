from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

# Handled by src/projects/tasks.py
RUN_PROJECT_JOB = "run_project"

# The template for code questions. The files of every kit are in scripts/kits
CODE_KIT = "verviq-code"
PROJECT_FOLDER = "/home/user/project"

MAX_PROJECT_FILES = 40
MAX_FILE_LENGTH = 50_000
MAX_PROJECT_LENGTH = 300_000
MAX_PATH_LENGTH = 200
MAX_HIDDEN_FILES = 10

MAX_RUNS_PER_ATTEMPT = 300
TEST_SECONDS = 60
START_SECONDS = 60
# Until the program of a preview answers
PREVIEW_START_SECONDS = 20
# Every update starts it again. E2B then removes the computer
PREVIEW_LIFETIME = timedelta(minutes=10)
# Characters of one error, and of everything a program printed, that are saved and shown
MAX_ERROR = 2000
MAX_OUTPUT = 4000
MAX_RESULTS = 200
MAX_REPORT_LENGTH = 1_000_000

LOG_FILE = "/tmp/program.log"


class ProjectKit(StrEnum):
    FRONTEND = "frontend"
    NODE = "node"
    PYTHON = "python"


@dataclass(frozen=True)
class Kit:
    name: str
    includes: str
    template: str
    port: int
    # Starts the program and restarts it after a change
    start_command: str
    # `{report}` is the file with the results
    test_command: str
    # Belongs to the kit, so nobody can replace it
    locked_files: str
    test_files: str
    # Written for people, and for the AI
    rules: str


# Not with npx, which waits 20 seconds for the internet
_NODE_TESTS = "node_modules/.bin/vitest run --reporter=json --outputFile={report}"
_NODE_TEST_FILES = r"(^|/)[^/]+\.(test|spec)\.[cm]?[jt]sx?$"
_NODE_LOCKED = (
    r"(^|/)(package(-lock)?\.json|vite(st)?\.(config|setup|workspace)\.[^/]+"
    r"|node_modules)(/|$)"
)

KITS = {
    ProjectKit.FRONTEND: Kit(
        name="Frontend",
        includes="React, Vite and Vitest",
        template="verviq-frontend",
        port=5173,
        start_command="node_modules/.bin/vite",
        test_command=_NODE_TESTS,
        locked_files=_NODE_LOCKED,
        test_files=_NODE_TEST_FILES,
        rules="`src/App.jsx` has the page as its default export. Styles are CSS files. "
        "Tests are named like `src/App.test.jsx` and use Vitest with React Testing "
        "Library and user-event",
    ),
    ProjectKit.NODE: Kit(
        name="Node backend",
        includes="Express, SQLite and Vitest",
        template="verviq-node",
        port=3000,
        start_command="node --watch server.js",
        test_command=_NODE_TESTS,
        locked_files=r"^server\.js$|" + _NODE_LOCKED,
        test_files=_NODE_TEST_FILES,
        rules="ES modules. `app.js` has the Express app as its default export and does "
        "not call `listen`. The database is SQLite with `better-sqlite3`. Tests are "
        "named like `app.test.js` and use Vitest with supertest",
    ),
    ProjectKit.PYTHON: Kit(
        name="Python backend",
        includes="FastAPI, Django, SQLite and pytest",
        template="verviq-python",
        port=8000,
        start_command=(
            "if [ -f manage.py ]; then python manage.py migrate --noinput; "
            "exec python manage.py runserver 0.0.0.0:8000; "
            "else exec uvicorn main:app --host 0.0.0.0 --port 8000 --reload; fi"
        ),
        test_command=(
            "if [ -f manage.py ]; then "
            "export DJANGO_SETTINGS_MODULE=config.settings; fi; "
            "python -m pytest -q -p no:cacheprovider --junitxml={report}"
        ),
        locked_files=(
            r"(^|/)(pytest\.ini|requirements\.txt|pyproject\.toml|tox\.ini|setup\.cfg"
            r"|sitecustomize\.py|pytest\.py)$"
        ),
        test_files=r"(^|/)(test_[^/]+|[^/]+_test|conftest)\.py$",
        rules="FastAPI: `main.py` has the application as `app`. Django: `manage.py` is in "
        "the main folder and the settings are `config.settings`. The database is "
        "SQLite. Tests are named like `test_main.py` and use pytest",
    ),
}


class RunKind(StrEnum):
    TEST = "test"
    PREVIEW = "preview"
    # With the hidden tests, after submitting
    FINAL = "final"
    # Opened by the team, after submitting
    TEAM_PREVIEW = "team_preview"


PREVIEW_KINDS = (RunKind.PREVIEW, RunKind.TEAM_PREVIEW)


class ProjectMessage:
    STARTED = "Your project is starting."
    FETCHED = "Run fetched successfully."
    KITS_FETCHED = "Kits fetched successfully."

    TESTING = "Your tests are running."
    OPENING = "The project is starting."
    OPENED = "The project is running."
    NOT_OPENED = "The project did not start. Please check the error below."
    ALL_PASSED = "All tests passed."
    SOME_PASSED = "{passed} of {total} tests passed."
    NO_RESULT = "The tests could not run. Please check the error below."
    TOO_SLOW = "The tests took too long and were stopped."
    FAILED = "We could not run the project. Please try again."

    NOT_A_PROJECT = "This is only possible in a project."
    NOT_AVAILABLE = "Projects cannot run right now. Please try again later."
    NOTHING_SAVED = "Please change something in the project first."
    NOTHING_HANDED_IN = "The candidate did not hand in a project."
    NOT_SUBMITTED = "The candidate has not submitted this project yet."
    ALL_PREVIEWS_USED = (
        "Too many projects are open right now. Please try again in a few minutes."
    )
    TOO_MANY = (
        "You have used all runs for this project. You can still change your work."
    )

    PATH_NOT_VALID = "Use a file name like src/App.jsx, without spaces."
    SAME_PATH = "Two files have the same name."
    TOO_LARGE = "The project is too large. Please make it smaller."
    LOCKED = "{path} belongs to the kit and cannot be changed."
    NO_TEST_FILE = "Add at least one test file with a name that fits the kit."

    # For the team, as the reason of a mark
    TESTS_PASSED = "{passed} of {total} hidden tests passed."
    TESTS_NOT_RUN = "The project could not run, so no hidden test passed."
