"""The only place that calls E2B. Code of candidates runs there, never on our server.

Only the worker imports this file, because the SDK is not needed by the API.
"""

import logging
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass

from e2b import (
    AsyncSandbox,
    AuthenticationException,
    CommandExitException,
    FileNotFoundException,
    NotFoundException,
    RateLimitException,
    SandboxNetworkOpts,
    SandboxNotRunningException,
    SandboxUnreachableException,
    TemplateException,
    TimeoutException,
)
from src.e2b.config import e2b_settings
from src.e2b.constants import REQUEST_TIMEOUT_SECONDS, E2BErrorCode
from src.e2b.exceptions import E2BError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CommandOutput:
    stdout: str
    stderr: str
    exit_code: int


def _translate(exc: Exception) -> E2BError:
    if isinstance(exc, AuthenticationException | TemplateException):
        # A wrong key or template: the same call would fail again
        return E2BError(E2BErrorCode.REFUSED, can_retry=False)
    if isinstance(exc, RateLimitException):
        return E2BError(E2BErrorCode.BUSY, can_retry=True)
    return E2BError(E2BErrorCode.UNAVAILABLE, can_retry=True)


class CodeSandbox:
    """One small computer at E2B."""

    def __init__(self, sandbox: AsyncSandbox) -> None:
        self._sandbox = sandbox

    async def write(self, path: str, content: str) -> None:
        try:
            await self._sandbox.files.write(
                path, content, request_timeout=REQUEST_TIMEOUT_SECONDS
            )
        except Exception as exc:
            # The SDK raises many unrelated types
            raise _translate(exc) from exc

    async def write_all(self, files: Mapping[str, str]) -> None:
        """Content by path."""
        try:
            await self._sandbox.files.write_files(
                [{"path": path, "data": content} for path, content in files.items()],
                request_timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            raise _translate(exc) from exc

    async def read(self, path: str) -> str | None:
        """None when there is no such file."""
        try:
            return await self._sandbox.files.read(
                path, request_timeout=REQUEST_TIMEOUT_SECONDS
            )
        except FileNotFoundException:
            return None
        except Exception as exc:
            raise _translate(exc) from exc

    @property
    def id(self) -> str:
        return self._sandbox.sandbox_id

    def find_url(self, port: int) -> str:
        """The public address of a program. Only for a sandbox made with `is_public`."""
        return f"https://{self._sandbox.get_host(port)}"

    async def run(
        self, command: str, *, folder: str, seconds: float
    ) -> CommandOutput | None:
        """The output, also of a command that fails. None when it took too long."""
        try:
            result = await self._sandbox.commands.run(
                command, cwd=folder, timeout=seconds
            )
        except CommandExitException as exc:
            return CommandOutput(exc.stdout, exc.stderr, exc.exit_code)
        except (SandboxNotRunningException, SandboxUnreachableException) as exc:
            # Both are also a TimeoutException, but the computer itself is gone
            raise _translate(exc) from exc
        except TimeoutException:
            return None
        except Exception as exc:
            raise _translate(exc) from exc
        return CommandOutput(result.stdout, result.stderr, result.exit_code)


def _read_key() -> str:
    if not e2b_settings.is_configured:
        raise E2BError(E2BErrorCode.NOT_CONFIGURED, can_retry=False)
    return e2b_settings.E2B_API_KEY.get_secret_value().strip()


async def create_sandbox(
    template: str | None, lifetime_seconds: int, *, is_public: bool = False
) -> CodeSandbox:
    """A new computer without internet. E2B removes it after `lifetime_seconds`.

    With `is_public`, everyone who knows its address can open the programs in it.
    """
    key = _read_key()
    network: SandboxNetworkOpts = {"allow_public_traffic": is_public}
    if is_public:
        # Development servers only answer to the name they know
        network["mask_request_host"] = "localhost:${PORT}"
    try:
        sandbox = await AsyncSandbox.create(
            template,
            timeout=lifetime_seconds,
            allow_internet_access=False,
            network=network,
            api_key=key,
            request_timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        raise _translate(exc) from exc
    return CodeSandbox(sandbox)


async def find_sandbox(sandbox_id: str, lifetime_seconds: int) -> CodeSandbox | None:
    """A computer that still runs, for `lifetime_seconds` more. None when it is gone."""
    key = _read_key()
    try:
        sandbox = await AsyncSandbox.connect(
            sandbox_id,
            timeout=lifetime_seconds,
            api_key=key,
            request_timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except (NotFoundException, SandboxNotRunningException):
        return None
    except Exception as exc:
        raise _translate(exc) from exc
    return CodeSandbox(sandbox)


async def remove_sandbox(sandbox_id: str) -> None:
    """Never fails: E2B removes it later by itself."""
    try:
        await AsyncSandbox.kill(
            sandbox_id, api_key=_read_key(), request_timeout=REQUEST_TIMEOUT_SECONDS
        )
    except Exception as exc:
        logger.warning("Sandbox not removed yet: %s", type(exc).__name__)


@asynccontextmanager
async def open_sandbox(
    template: str | None, lifetime_seconds: int
) -> AsyncIterator[CodeSandbox]:
    """A new computer that is removed afterwards, also when this worker stops."""
    sandbox = await create_sandbox(template, lifetime_seconds)
    try:
        yield sandbox
    finally:
        await remove_sandbox(sandbox.id)
