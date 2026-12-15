"""Ответы синхронизации и недельной статистики."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


class SyncResult(BaseModel):
    workouts_count: int
    synced_at: datetime


class WeeklySummary(BaseModel):
    athlete_id: int
    week_start: date
    workouts_count: int
    duration_minutes: int
    sets_count: int
    repetitions_total: int
    volume_kg: Decimal
    synced_at: datetime
