"""API тренировок и истории за период."""

from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.dependencies import FilterId, Limit, Offset, RecordId, Service
from app.api.errors import ERROR_RESPONSES
from app.schemas.records import WorkoutDate, WorkoutInput, WorkoutRead

router = APIRouter(prefix="/workouts", tags=["Тренировки"], responses=ERROR_RESPONSES)


@router.post("", response_model=WorkoutRead, status_code=201, summary="Создать тренировку")
def create_workout(data: WorkoutInput, service: Service):
    return service.create("workouts", data.model_dump())


@router.get("", response_model=list[WorkoutRead], summary="История тренировок")
def list_workouts(
    service: Service, athlete_id: FilterId = None,
    date_from: Annotated[WorkoutDate | None, Query()] = None,
    date_to: Annotated[WorkoutDate | None, Query()] = None,
    limit: Limit = 50, offset: Offset = 0,
):
    """Обе даты включаются в период. Сначала выводятся новые тренировки."""
    return service.list(
        "workouts", limit=limit, offset=offset, filters={"athlete_id": athlete_id},
        date_from=date_from, date_to=date_to,
    )


@router.get("/{workout_id}", response_model=WorkoutRead, summary="Получить тренировку")
def get_workout(workout_id: RecordId, service: Service):
    return service.get("workouts", workout_id)


@router.put("/{workout_id}", response_model=WorkoutRead, summary="Обновить тренировку")
def update_workout(workout_id: RecordId, data: WorkoutInput, service: Service):
    """Полная замена полей: пропущенное примечание очищается."""
    return service.update("workouts", workout_id, data.model_dump())


@router.delete("/{workout_id}", status_code=204, summary="Удалить тренировку с подходами")
def delete_workout(workout_id: RecordId, service: Service) -> Response:
    service.delete("workouts", workout_id)
    return Response(status_code=204)
