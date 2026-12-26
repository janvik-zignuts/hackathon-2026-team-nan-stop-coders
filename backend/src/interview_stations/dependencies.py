from typing import Annotated

from fastapi import Depends
from fastapi.security import APIKeyCookie

from src.auth.dependencies import DbSession
from src.interview_stations import service
from src.interview_stations.constants import STATION_COOKIE
from src.interview_stations.exceptions import NoStationError
from src.interview_stations.service import CurrentStation
from src.interview_stations.utils import read_station_cookie

station_cookie = APIKeyCookie(
    name=STATION_COOKIE,
    scheme_name="StationCookie",
    auto_error=False,
    description="Set by `POST /public/interview-stations/claim`",
)


async def get_station(
    session: DbSession, token: Annotated[str | None, Depends(station_cookie)]
) -> CurrentStation:
    """The computer of one interviewer. HR can take the place away at any time."""
    station_id = read_station_cookie(token)
    if station_id is None:
        raise NoStationError
    return await service.load_station(session, station_id)


Station = Annotated[CurrentStation, Depends(get_station)]
