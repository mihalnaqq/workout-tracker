"""API справочника упражнений."""

from fastapi import APIRouter, Response

from app.api.dependencies import Limit, Offset, RecordId, Service
from app.api.errors import ERROR_RESPONSES
from app.schemas.records import ExerciseInput, ExerciseRead

router = APIRouter(prefix="/exercises", tags=["Упражнения"], responses=ERROR_RESPONSES)


@router.post("", response_model=ExerciseRead, status_code=201, summary="Создать упражнение")
def create_exercise(data: ExerciseInput, service: Service):
    return service.create("exercises", data.model_dump())


@router.get("", response_model=list[ExerciseRead], summary="Список упражнений")
def list_exercises(service: Service, limit: Limit = 50, offset: Offset = 0):
    return service.list("exercises", limit=limit, offset=offset)


@router.get("/{exercise_id}", response_model=ExerciseRead, summary="Получить упражнение")
def get_exercise(exercise_id: RecordId, service: Service):
    return service.get("exercises", exercise_id)


@router.put("/{exercise_id}", response_model=ExerciseRead, summary="Обновить упражнение")
def update_exercise(exercise_id: RecordId, data: ExerciseInput, service: Service):
    return service.update("exercises", exercise_id, data.model_dump())


@router.delete("/{exercise_id}", status_code=204, summary="Удалить упражнение")
def delete_exercise(exercise_id: RecordId, service: Service) -> Response:
    service.delete("exercises", exercise_id)
    return Response(status_code=204)
