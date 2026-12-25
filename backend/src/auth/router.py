from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Response

from src.auth import service
from src.auth.constants import SESSION_COOKIE, AuthMessage
from src.auth.dependencies import ActiveUser, DbSession, LoggedIn
from src.auth.schemas import (
    ChangePasswordRequest,
    CurrentUserRead,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdate,
    ResetPasswordRequest,
)
from src.auth.utils import clear_session_cookies, set_session_cookies
from src.exceptions import raise_api_error
from src.schemas import ApiResponse, EmptyData, error_responses, success

router = APIRouter(prefix="/auth", tags=["auth"])

NOT_LOGGED_IN = "Not logged in, or the session has ended"
WRONG_ORIGIN = "The request did not come from the frontend"


@router.post(
    "/login",
    operation_id="login",
    summary="Log in",
    description=(
        "Public. Sets two HttpOnly cookies: an access token (15 minutes by default) and a "
        "refresh token. The login ends after 7 days by default. Returns the same data as "
        "`GET /auth/me`. Five wrong passwords in a row lock the account for 15 minutes. "
        "Send `portal` to accept only the accounts that belong to that login page."
    ),
    responses=error_responses(
        {
            401: "Incorrect email or password",
            403: "The account belongs to the other login page, the account or "
            "organisation is not active, or the request did not come from the frontend",
            422: "Validation failed",
            423: "Locked after too many wrong passwords",
        }
    ),
)
async def login(
    data: LoginRequest, response: Response, session: DbSession
) -> ApiResponse[CurrentUserRead]:
    try:
        context, tokens = await service.login(
            session, data.email, data.password.get_secret_value(), data.portal
        )
        set_session_cookies(response, tokens)
        return success(AuthMessage.LOGGED_IN, CurrentUserRead.model_validate(context))
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/refresh",
    operation_id="refresh_session",
    summary="Refresh the session",
    description=(
        "Public: uses only the refresh cookie. Call it once when an API returns 401, then "
        "repeat that API call. Replaces both tokens; it does not extend the 7 days. Using "
        "an old refresh token cancels the session, except within 30 seconds of its "
        "replacement, when it gives the same new refresh token again."
    ),
    responses=error_responses(
        {
            401: "The session has ended. Cookies are cleared; log in again",
            403: WRONG_ORIGIN,
        }
    ),
)
async def refresh_session(
    response: Response,
    session: DbSession,
    refresh_token: Annotated[
        str | None, Cookie(alias=SESSION_COOKIE, include_in_schema=False)
    ] = None,
) -> ApiResponse[EmptyData]:
    try:
        tokens = await service.refresh(session, refresh_token)
        set_session_cookies(response, tokens)
        return success(AuthMessage.REFRESHED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/logout",
    operation_id="logout",
    summary="Log out from this device",
    description="Requires login. Cancels this session at once and clears the cookies.",
    responses=error_responses({401: NOT_LOGGED_IN, 403: WRONG_ORIGIN}),
)
async def logout(
    response: Response, current: LoggedIn, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.logout(session, current)
        clear_session_cookies(response)
        return success(AuthMessage.LOGGED_OUT, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/logout-all",
    operation_id="logout_all",
    summary="Log out from all devices",
    description="Requires login. Cancels every session of this person, including this one.",
    responses=error_responses({401: NOT_LOGGED_IN, 403: WRONG_ORIGIN}),
)
async def logout_all(
    response: Response, current: LoggedIn, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.logout_all(session, current)
        clear_session_cookies(response)
        return success(AuthMessage.LOGGED_OUT_ALL, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/change-password",
    operation_id="change_password",
    summary="Change password",
    description=(
        "Requires login; no permission needed. Logs out every other device. Wrong current "
        "passwords count towards the same lock as login. The new password must differ "
        "from the current one."
    ),
    responses=error_responses(
        {
            400: "The current password is incorrect",
            401: NOT_LOGGED_IN,
            403: "The account or organisation is not active; or the request did not come "
            "from the frontend",
            422: "Validation failed, or the new password is the current one",
            423: "Locked after too many wrong passwords",
        }
    ),
)
async def change_password(
    data: ChangePasswordRequest,
    current: LoggedIn,
    context: ActiveUser,
    session: DbSession,
) -> ApiResponse[EmptyData]:
    try:
        await service.change_password(
            session,
            context,
            current.session_id,
            current_password=data.current_password.get_secret_value(),
            new_password=data.new_password.get_secret_value(),
        )
        return success(AuthMessage.PASSWORD_CHANGED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/forgot-password",
    operation_id="forgot_password",
    summary="Ask for a password reset link",
    description=(
        "Public. Always gives the same reply, whether or not the email has an account. "
        "The link is emailed after the reply, works once and lasts 30 minutes. A new link "
        "cancels the old one. At most one email per account is sent every minute."
    ),
    responses=error_responses({403: WRONG_ORIGIN, 422: "Validation failed"}),
)
async def forgot_password(
    data: ForgotPasswordRequest, background_tasks: BackgroundTasks
) -> ApiResponse[EmptyData]:
    try:
        # All the work runs after the reply, so its timing reveals nothing either
        background_tasks.add_task(service.send_password_reset, data.email)
        return success(AuthMessage.RESET_REQUESTED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/reset-password",
    operation_id="reset_password",
    summary="Set a new password with a reset link",
    description=(
        "Public: the token is the only credential, and goes in the body. Logs out every "
        "device and removes the lock after wrong passwords. Does not reactivate an "
        "inactive account or organisation. Does not log in. The new password must differ "
        "from the current one; if it does not, the link keeps working."
    ),
    responses=error_responses(
        {
            400: "The link is not valid, was used or replaced, or has expired",
            403: WRONG_ORIGIN,
            422: "Validation failed, or the new password is the current one",
        }
    ),
)
async def reset_password(
    data: ResetPasswordRequest, response: Response, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.reset_password(
            session,
            data.token.get_secret_value(),
            data.new_password.get_secret_value(),
        )
        clear_session_cookies(response)
        return success(AuthMessage.PASSWORD_RESET, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/me",
    operation_id="get_current_user",
    summary="Who am I",
    description=(
        "Requires login; no permission needed. Returns the person, organisation, roles, "
        "modules and permissions, so the frontend can build the menu. Read from the "
        "database each time, so access changes show on the next call."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: "The account or organisation is not active"}
    ),
)
async def get_current_user(context: ActiveUser) -> ApiResponse[CurrentUserRead]:
    try:
        return success(
            AuthMessage.CURRENT_USER, CurrentUserRead.model_validate(context)
        )
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/me",
    operation_id="update_profile",
    summary="Change my name",
    description=(
        "Requires login; no permission needed. Changes only the person's own full name. "
        "The email, roles, modules and ownership cannot be changed here."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "The account or organisation is not active; or the request did not come "
            "from the frontend",
            422: "Validation failed",
        }
    ),
)
async def update_profile(
    data: ProfileUpdate, context: ActiveUser, session: DbSession
) -> ApiResponse[CurrentUserRead]:
    try:
        await service.update_profile(session, context, data.name)
        return success(
            AuthMessage.PROFILE_UPDATED, CurrentUserRead.model_validate(context)
        )
    except Exception as exc:
        raise_api_error(exc)
