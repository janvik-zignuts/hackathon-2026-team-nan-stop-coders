from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from src.analytics import service
from src.analytics.constants import AnalyticsMessage
from src.analytics.schemas import CampaignAnalytics, Dashboard
from src.analytics.service import AnalyticsFilter
from src.auth.dependencies import DbSession, require_permission
from src.auth.service import AuthContext
from src.exceptions import raise_api_error
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(prefix="/analytics", tags=["analytics"])

CanRead = Annotated[AuthContext, Depends(require_permission("dashboard.read"))]

ERRORS = {
    400: AnalyticsMessage.DATE_ORDER,
    401: "Not logged in, or the session has ended",
    403: "No permission, or the account or organisation is not active",
    422: "Validation failed",
}


def read_filter(
    from_day: Annotated[
        date | None,
        Query(alias="from", description="Applied on or after this day"),
    ] = None,
    to_day: Annotated[
        date | None, Query(alias="to", description="Applied on or before this day")
    ] = None,
    job_id: Annotated[IdStr | None, Query(description="Only this job")] = None,
) -> AnalyticsFilter:
    return AnalyticsFilter(from_day=from_day, to_day=to_day, job_id=job_id)


Filters = Annotated[AnalyticsFilter, Depends(read_filter)]


@router.get(
    "/dashboard",
    operation_id="get_dashboard",
    summary="Get the dashboard of the organisation",
    description=(
        "Needs `dashboard.read`. Without `campaigns.read`, only campaigns the person is "
        "assigned to are counted. The filters change `candidates`, `on_hold`, `stages` "
        "and `recent_interviews`. Days are in the organisation's timezone."
    ),
    responses=error_responses(ERRORS),
)
async def get_dashboard(
    context: CanRead, session: DbSession, filters: Filters
) -> ApiResponse[Dashboard]:
    try:
        dashboard = await service.read_dashboard(session, context, filters)
        return success(AnalyticsMessage.DASHBOARD_FETCHED, dashboard)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/campaigns/{campaign_id}",
    operation_id="get_campaign_analytics",
    summary="Get the results of one campaign",
    description=(
        "Needs `dashboard.read`, and `campaigns.read` or an assignment to the campaign. "
        "Average scores also need `candidates.read`. People whose data was deleted are "
        "not counted."
    ),
    responses=error_responses({**ERRORS, 404: "Not found in your organisation"}),
)
async def get_campaign_analytics(
    campaign_id: Annotated[IdStr, Path(description="Campaign ID")],
    context: CanRead,
    session: DbSession,
    filters: Filters,
) -> ApiResponse[CampaignAnalytics]:
    try:
        analytics = await service.read_campaign_analytics(
            session, context, campaign_id, filters
        )
        return success(AnalyticsMessage.CAMPAIGN_FETCHED, analytics)
    except Exception as exc:
        raise_api_error(exc)
