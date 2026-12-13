"""API профилей спортсменов."""

from fastapi import APIRouter, Response

from app.api.dependencies import Limit, Offset, RecordId, Service
from app.api.errors import ERROR_RESPONSES
from app.schemas.records import AthleteInput, AthleteRead

router = APIRouter(prefix="/athletes", tags=["Спортсмены"], responses=ERROR_RESPONSES)


@router.post("", response_model=AthleteRead, status_code=201, summary="Создать спортсмена")
def create_athlete(data: AthleteInput, service: Service):
    return service.create("athletes", data.model_dump())


@router.get("", response_model=list[AthleteRead], summary="Список спортсменов")
def list_athletes(service: Service, limit: Limit = 50, offset: Offset = 0):
    return service.list("athletes", limit=limit, offset=offset)


@router.get("/{athlete_id}", response_model=AthleteRead, summary="Получить спортсмена")
def get_athlete(athlete_id: RecordId, service: Service):
    return service.get("athletes", athlete_id)


@router.put("/{athlete_id}", response_model=AthleteRead, summary="Обновить спортсмена")
def update_athlete(athlete_id: RecordId, data: AthleteInput, service: Service):
    return service.update("athletes", athlete_id, data.model_dump())


@router.delete("/{athlete_id}", status_code=204, summary="Удалить спортсмена")
def delete_athlete(athlete_id: RecordId, service: Service) -> Response:
    service.delete("athletes", athlete_id)
    return Response(status_code=204)
