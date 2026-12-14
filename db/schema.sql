DROP TABLE IF EXISTS audit_log, alerts, thresholds, readings, sensors, patients, nurses CASCADE;

-- Пациенты
CREATE TABLE patients (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,
    last_name   TEXT,
    first_name  TEXT,
    middle_name TEXT,
    age         SMALLINT CHECK (age BETWEEN 0 AND 130),
    bed         TEXT,
    notes       TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Датчики
CREATE TABLE sensors (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id  BIGINT NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    type        TEXT NOT NULL,
    unit        TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active','inactive')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_patients_last_name ON patients(last_name);

-- Сырые измерения
CREATE TABLE readings (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sensor_id  BIGINT NOT NULL REFERENCES sensors(id) ON DELETE CASCADE,
    ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
    value      NUMERIC NOT NULL
);

CREATE INDEX idx_readings_sensor_ts ON readings(sensor_id, ts DESC);

-- Пороги
CREATE TABLE thresholds (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sensor_id     BIGINT NOT NULL REFERENCES sensors(id) ON DELETE CASCADE,
    min_value     NUMERIC,
    max_value     NUMERIC,
    level         TEXT NOT NULL CHECK (level IN ('warning','critical')),
    duration_sec  INT NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (min_value IS NOT NULL OR max_value IS NOT NULL)
);
CREATE INDEX idx_thresholds_sensor ON thresholds(sensor_id);

-- Алерты
CREATE TABLE alerts (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id       BIGINT NOT NULL REFERENCES patients(id),
    sensor_id        BIGINT NOT NULL REFERENCES sensors(id),
    reading_id       BIGINT REFERENCES readings(id),
    level            TEXT NOT NULL CHECK (level IN ('warning','critical')),
    message          TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'new'
                     CHECK (status IN ('new','acknowledged','resolved')),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    acknowledged_at  TIMESTAMPTZ,
    acknowledged_by  TEXT,
    resolved_at      TIMESTAMPTZ
);
CREATE INDEX idx_alerts_status_created ON alerts(status, created_at DESC);

CREATE UNIQUE INDEX uq_alerts_open ON alerts(sensor_id, level)
    WHERE status IN ('new','acknowledged');

-- Аудит
CREATE TABLE audit_log (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor      TEXT,
    action     TEXT NOT NULL,
    entity     TEXT NOT NULL,
    entity_id  BIGINT,
    ts         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_audit_ts ON audit_log(ts DESC);

-- Медсёстры
CREATE TABLE nurses (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name        TEXT NOT NULL,
    telegram_chat_id BIGINT UNIQUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Привязка медсестры к пациенту
ALTER TABLE patients
    ADD COLUMN IF NOT EXISTS nurse_id BIGINT REFERENCES nurses(id) ON DELETE SET NULL;

-- Очистка старых данных
CREATE OR REPLACE FUNCTION cleanup_old_readings(days_to_keep INT DEFAULT 30)
RETURNS integer AS $$
DECLARE
    deleted_count integer;
BEGIN
    DELETE FROM readings
    WHERE ts < now() - make_interval(days => days_to_keep);
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;