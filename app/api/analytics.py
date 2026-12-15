"""Ручное обновление снимка и недельный отчёт в Swagger UI."""

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.analytics.sync import synchronize
from app.analytics.weekly import weekly_summary
from app.api.dependencies import FilterId, Limit, Offset
from app.schemas.analytics import SyncResult, WeeklySummary
from app.schemas.records import WorkoutDate

router = APIRouter(prefix="/analytics", tags=["Аналитика"], responses={
    409: {"description": "Обновление уже выполняется или ещё нет снимка"},
    503: {"description": "База недоступна или запрос не выполнен"},
})


@router.post("/sync", response_model=SyncResult, summary="Обновить аналитику из PostgreSQL")
def sync_analytics(request: Request):
    """Полностью заменяет снимок ClickHouse. Выполните после изменения тренировок."""
    return synchronize(request.app.state.settings)


@router.get("/weekly", response_model=list[WeeklySummary], summary="Статистика по неделям")
def get_weekly_summary(
    request: Request, athlete_id: FilterId = None,
    date_from: Annotated[WorkoutDate | None, Query()] = None,
    date_to: Annotated[WorkoutDate | None, Query()] = None,
    limit: Limit = 50, offset: Offset = 0,
):
    """Неделя начинается в понедельник. Даты ограничивают сами тренировки включительно.

    synced_at показывает время снимка; изменения попадут сюда после /analytics/sync.
    Пустой период или неизвестный спортсмен возвращают [].
    """
    return weekly_summary(
        request.app.state.settings, athlete_id=athlete_id,
        date_from=date_from, date_to=date_to, limit=limit, offset=offset,
    )
