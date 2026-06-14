"""Guardia di budget per sessione: blocca se un colloquio supera la soglia.

Calcolata sommando i cost_usd di api_call_log filtrati per session_id.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import settings
from app.db.models import ApiCallLog


class BudgetExceeded(Exception):
    def __init__(self, session_id: str, current_usd: float, limit_usd: float) -> None:
        self.session_id = session_id
        self.current_usd = current_usd
        self.limit_usd = limit_usd
        super().__init__(
            f"Session {session_id} cost ${current_usd:.4f} exceeded limit ${limit_usd:.2f}"
        )


async def current_session_cost(db: AsyncSession, session_id: str) -> float:
    stmt = select(func.coalesce(func.sum(ApiCallLog.cost_usd), 0.0)).where(
        ApiCallLog.session_id == session_id
    )
    result = await db.execute(stmt)
    return float(result.scalar_one() or 0.0)


async def assert_under_budget(db: AsyncSession, session_id: str) -> None:
    cost = await current_session_cost(db, session_id)
    if cost >= settings.cost_alert_usd_per_interview:
        raise BudgetExceeded(
            session_id=session_id,
            current_usd=cost,
            limit_usd=settings.cost_alert_usd_per_interview,
        )
