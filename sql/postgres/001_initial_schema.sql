CREATE TABLE athletes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT athletes_name_not_blank CHECK (name ~ '[^[:space:]]')
);

CREATE TABLE exercises (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    muscle_group VARCHAR(80),
    CONSTRAINT exercises_name_not_blank CHECK (name ~ '[^[:space:]]'),
    CONSTRAINT exercises_muscle_group_not_blank
        CHECK (muscle_group IS NULL OR muscle_group ~ '[^[:space:]]')
);

CREATE TABLE workouts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    athlete_id BIGINT NOT NULL,
    workout_date DATE NOT NULL,
    duration_minutes INTEGER NOT NULL,
    notes TEXT,
    CONSTRAINT workouts_athlete_fk
        FOREIGN KEY (athlete_id) REFERENCES athletes (id) ON DELETE RESTRICT,
    CONSTRAINT workouts_duration_positive CHECK (duration_minutes > 0)
);

CREATE TABLE workout_sets (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workout_id BIGINT NOT NULL,
    exercise_id BIGINT NOT NULL,
    set_number INTEGER NOT NULL,
    repetitions INTEGER NOT NULL,
    weight_kg NUMERIC(7, 2) NOT NULL,
    CONSTRAINT workout_sets_workout_fk
        FOREIGN KEY (workout_id) REFERENCES workouts (id) ON DELETE CASCADE,
    CONSTRAINT workout_sets_exercise_fk
        FOREIGN KEY (exercise_id) REFERENCES exercises (id) ON DELETE RESTRICT,
    CONSTRAINT workout_sets_number_positive CHECK (set_number > 0),
    CONSTRAINT workout_sets_repetitions_positive CHECK (repetitions > 0),
    CONSTRAINT workout_sets_weight_valid
        CHECK (weight_kg >= 0 AND weight_kg < 'Infinity'::NUMERIC),
    CONSTRAINT workout_sets_number_unique
        UNIQUE (workout_id, exercise_id, set_number)
);

-- Поиск тренировок спортсмена за диапазон дат.
CREATE INDEX idx_workouts_athlete_date ON workouts (athlete_id, workout_date);

-- Поиск использований упражнения, в том числе при проверке его удаления.
CREATE INDEX idx_workout_sets_exercise ON workout_sets (exercise_id);
