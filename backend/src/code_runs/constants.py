from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

from src.questions.constants import CodeLanguage

# Handled by src/code_runs/tasks.py
RUN_CODE_JOB = "run_code"

MAX_RUNS_PER_ATTEMPT = 200
MAX_CUSTOM_INPUT = 5000
# After this the candidate can run again, for example when no worker is running
GIVE_UP_AFTER = timedelta(minutes=3)

FOLDER = "/home/user/answer"
# In every sandbox, also without the kits
BASIC_LANGUAGES = frozenset({CodeLanguage.PYTHON, CodeLanguage.JAVASCRIPT})
INPUT_FILE = "input.txt"
ERROR_FILE = "errors.txt"
# Bytes that are read. The right output of a test is much shorter
MAX_OUTPUT_BYTES = 32_000
MAX_ERROR_BYTES = 4000
# Characters that are saved and shown
MAX_SHOWN = 2000
# A program cannot fill the disk. In KB
MAX_FILE_KB = 20_000
COMPILE_SECONDS = 30
# A program that never ends would keep everyone waiting, so the other tests are skipped
MAX_TOO_SLOW = 3
# Added to a limit inside the sandbox, for the way there and back
EXTRA_SECONDS = 5
START_SECONDS = 60
# Of E2B, one right after the other, while a candidate waits
MAX_TRIES = 2

# The exit codes of the `timeout` command
TOO_SLOW_CODE = 124
KILLED_CODE = 137


@dataclass(frozen=True)
class Program:
    filename: str
    command: str
    # For one test
    seconds: int
    compile_command: str = ""


PROGRAMS = {
    CodeLanguage.PYTHON: Program("main.py", "python3 main.py", seconds=5),
    CodeLanguage.JAVASCRIPT: Program("main.js", "node main.js", seconds=5),
    CodeLanguage.JAVA: Program(
        "Main.java",
        "java -Xmx384m Main",
        seconds=8,
        compile_command="javac Main.java",
    ),
    CodeLanguage.CPP: Program(
        "main.cpp",
        "./main",
        seconds=5,
        compile_command="g++ -O2 -std=c++17 -o main main.cpp",
    ),
}


class RunStatus(StrEnum):
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class TestStatus(StrEnum):
    __test__ = False

    PASSED = "passed"
    WRONG_OUTPUT = "wrong_output"
    TOO_SLOW = "too_slow"
    CRASHED = "crashed"
    # Only for the candidate's own input, which has no right output
    FINISHED = "finished"


class CodeRunMessage:
    STARTED = "Your code is running."
    FETCHED = "Run fetched successfully."

    ALL_PASSED = "All examples passed."
    SOME_PASSED = "{passed} of {total} examples passed."
    NOT_COMPILED = "Your code could not be compiled."
    FINISHED = "Your code has finished."
    FAILED = "We could not run your code. Please try again."

    NOT_AVAILABLE = (
        "Code cannot be run right now. Your work is still saved, so please continue."
    )
    LANGUAGE_NOT_OFFERED = "This task does not offer this language."
    NO_PROBLEM = "This task does not have this problem."
    NO_CODE = "This task does not ask for code."
    NO_EXAMPLES = "This task has no examples. Add your own input to run your code."
    WAIT = "Your last run is not finished yet. Please wait a moment."
    TOO_MANY = "You have used all runs for this task. You can still change your code."

    # For the team, as the reason of a mark
    TESTS_PASSED = "{passed} of {total} hidden tests passed."
    TESTS_NOT_COMPILED = "The code could not be compiled, so no hidden test passed."
    TESTS_NO_CODE = "Nothing was handed in for this problem, so no hidden test passed."
