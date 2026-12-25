"""Records when things happen in an interview, to find out where the time goes.

It holds times, counts and labels only, never what anyone said. Read it with
`python -m voice_agent.report`.
"""

import json
import logging
import time
from pathlib import Path
from typing import TextIO

logger = logging.getLogger(__name__)

FILE_PREFIX = "timeline-"
LOG_PREFIX = "TIMELINE "


class Timeline:
    """One line of JSON for each moment. Without a path, it records nothing."""

    def __init__(self, path: Path | None = None, *, to_log: bool = False) -> None:
        self._path = path
        self._to_log = to_log
        self._file: TextIO | None = None

    def mark(self, name: str, *, at: float | None = None, **values: object) -> None:
        """Never raises, because measuring must not break an interview."""
        if self._path is None:
            return
        moment = {"name": name, "at": time.time() if at is None else at, **values}
        try:
            if self._file is None:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                # Line by line, so that a run that is killed can still be read
                self._file = self._path.open("a", encoding="utf-8", buffering=1)
            line = json.dumps(moment, default=str)
            self._file.write(line + "\n")
            if self._to_log:
                # Not through logging, which would change the format
                print(f"{LOG_PREFIX}{line}", flush=True)
        except (OSError, ValueError):
            logger.warning("The timeline cannot be written", exc_info=True)
            self._path = None

    def close(self) -> None:
        self._path = None
        if self._file is not None:
            self._file.close()
            self._file = None
