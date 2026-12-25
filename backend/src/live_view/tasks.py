from src.database import async_session_factory
from src.live_view import service


async def end_silent_viewings() -> None:
    async with async_session_factory() as session:
        await service.end_silent(session)
