CREATE TABLE IF NOT EXISTS workout_facts
(
    workout_id UInt64,
    athlete_id UInt64,
    workout_date String,
    week_start String,
    duration_minutes UInt32,
    sets_count UInt64,
    repetitions_total UInt64,
    volume_kg Decimal(38, 2),
    synced_at DateTime64(6, 'UTC')
)
ENGINE = MergeTree
ORDER BY (athlete_id, workout_date, workout_id)
