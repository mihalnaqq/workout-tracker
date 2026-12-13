"""Общие зависимости и параметры маршрутов."""

from typing import Annotated

from fastapi import Depends, Path, Query, Request

from app.schemas.records import MAX_ID
from app.services.tracking import TrackingService


def get_tracking_service(request: Request) -> TrackingService:
    return TrackingService(request.app.state.settings)


Service = Annotated[TrackingService, Depends(get_tracking_service)]
RecordId = Annotated[int, Path(ge=1, le=MAX_ID)]
FilterId = Annotated[int | None, Query(ge=1, le=MAX_ID)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=2**31 - 1)]
