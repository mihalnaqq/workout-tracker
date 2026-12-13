"""Проверка данных перед обращением к PostgreSQL."""

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

MAX_ID = 2**63 - 1
Identifier = Annotated[int, Field(strict=True, ge=1, le=MAX_ID)]
PositiveInteger = Annotated[int, Field(strict=True, ge=1, le=2**31 - 1)]
Name = Annotated[str, Field(min_length=1, max_length=120)]
MuscleGroup = Annotated[str, Field(min_length=1, max_length=80)]


def validate_date_format(value):
    if type(value) is date:
        return value
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Дата должна иметь формат YYYY-MM-DD")
    return value


WorkoutDate = Annotated[date, BeforeValidator(validate_date_format)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AthleteInput(InputModel):
    name: Name = Field(examples=["Иван"])


class AthleteRead(AthleteInput):
    id: int
    created_at: datetime


class ExerciseInput(InputModel):
    name: Name = Field(examples=["Приседания"])
    muscle_group: MuscleGroup | None = Field(default=None, examples=["Ноги"])


class ExerciseRead(ExerciseInput):
    id: int


class WorkoutInput(InputModel):
    athlete_id: Identifier
    workout_date: WorkoutDate = Field(examples=["2026-12-13"])
    duration_minutes: PositiveInteger = Field(examples=[60])
    notes: Annotated[str, Field(max_length=10000)] | None = None


class WorkoutRead(WorkoutInput):
    id: int


class WorkoutSetInput(InputModel):
    workout_id: Identifier
    exercise_id: Identifier
    set_number: PositiveInteger = Field(examples=[1])
    repetitions: PositiveInteger = Field(examples=[10])
    weight_kg: Annotated[
        Decimal,
        Field(ge=0, le=Decimal("99999.99"), decimal_places=2, allow_inf_nan=False),
    ] = Field(examples=["20.25"])


class WorkoutSetRead(WorkoutSetInput):
    id: int
