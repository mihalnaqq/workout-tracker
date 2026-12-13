"""API выполненных подходов."""

from fastapi import APIRouter, Response

from app.api.dependencies import FilterId, Limit, Offset, RecordId, Service
from app.api.errors import ERROR_RESPONSES
from app.schemas.records import WorkoutSetInput, WorkoutSetRead

router = APIRouter(prefix="/workout-sets", tags=["Подходы"], responses=ERROR_RESPONSES)


@router.post("", response_model=WorkoutSetRead, status_code=201, summary="Добавить подход")
def create_set(data: WorkoutSetInput, service: Service):
    return service.create("workout_sets", data.model_dump())


@router.get("", response_model=list[WorkoutSetRead], summary="Список подходов")
def list_sets(
    service: Service, workout_id: FilterId = None, exercise_id: FilterId = None,
    limit: Limit = 50, offset: Offset = 0,
):
    return service.list(
        "workout_sets", limit=limit, offset=offset,
        filters={"workout_id": workout_id, "exercise_id": exercise_id},
    )


@router.get("/{set_id}", response_model=WorkoutSetRead, summary="Получить подход")
def get_set(set_id: RecordId, service: Service):
    return service.get("workout_sets", set_id)


@router.put("/{set_id}", response_model=WorkoutSetRead, summary="Обновить подход")
def update_set(set_id: RecordId, data: WorkoutSetInput, service: Service):
    return service.update("workout_sets", set_id, data.model_dump())


@router.delete("/{set_id}", status_code=204, summary="Удалить подход")
def delete_set(set_id: RecordId, service: Service) -> Response:
    service.delete("workout_sets", set_id)
    return Response(status_code=204)
