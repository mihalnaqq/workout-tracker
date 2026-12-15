SELECT
    athlete_id,
    week_start,
    count() AS workouts_count,
    sum(duration_minutes) AS duration_minutes,
    sum(sets_count) AS sets_count,
    sum(repetitions_total) AS repetitions_total,
    toString(sum(volume_kg)) AS volume_kg,
    formatDateTime(max(synced_at), '%Y-%m-%dT%H:%i:%S.%fZ', 'UTC') AS synced_at
FROM workout_facts
WHERE ({athlete_id:UInt64} = 0 OR athlete_id = {athlete_id:UInt64})
    AND workout_date >= {date_from:String}
    AND workout_date <= {date_to:String}
GROUP BY athlete_id, week_start
ORDER BY week_start DESC, athlete_id
LIMIT {limit:UInt32} OFFSET {offset:UInt32}
