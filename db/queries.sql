-- Аналитические запросы для защиты проекта.

-- ПОСЛЕДНИЕ ПОКАЗАНИЯ ПО ВСЕМ ДАТЧИКАМ
--SET enable_seqscan = off;
--EXPLAIN ANALYZE
SELECT DISTINCT ON (s.id)
       s.id AS sensor_id,
       s.type,
       s.unit,
       r.value,
       r.ts
FROM sensors s
LEFT JOIN readings r ON r.sensor_id = s.id
WHERE s.patient_id = 1
ORDER BY s.id, r.ts DESC;

--SET enable_seqscan = on;

-- СРЕДНИЙ ПУЛЬС ПО ЧАСАМ ЗА ПОСЛЕДНИЕ 24 ЧАСА
-- Сравниваем два источника пульса — PPG (id=1) и ЭКГ (id=3).
SELECT s.type AS sensor_type,
       date_trunc('hour', r.ts) AS hour_bucket,
       round(avg(r.value)::numeric, 1) AS avg_value,
       count(r.id) AS readings_count
FROM readings r
JOIN sensors s ON s.id = r.sensor_id
WHERE s.type IN ('heart_rate_ppg', 'heart_rate_ecg')
  AND r.ts > now() - interval '24 hours'
GROUP BY s.type, hour_bucket
ORDER BY hour_bucket DESC, s.type;

-- МИН/МАКС/СРЕДНЯЯ ТЕМПЕРАТУРА ПО ДНЯМ
SELECT date_trunc('day', r.ts) AS day,
       min(r.value) AS min_temp,
       max(r.value) AS max_temp,
       round(avg(r.value)::numeric, 2) AS avg_temp,
       count(*) FILTER (WHERE r.value > 38.0) AS fever_episodes
FROM readings r
JOIN sensors s ON s.id = r.sensor_id
WHERE s.type = 'temperature'
GROUP BY day
ORDER BY day DESC;

-- ВРЕМЯ РЕАКЦИИ НА АЛЕРТЫ "Как быстро медсестра нажимает 'Принять'"
SELECT
    count(*) AS total_alerts,
    count(*) FILTER (WHERE status = 'new') AS still_new,
    count(*) FILTER (WHERE status IN ('acknowledged', 'resolved')) AS handled,
    round(avg(extract(epoch from (acknowledged_at - created_at)))::numeric, 1) AS avg_ack_seconds,
    round(max(extract(epoch from (acknowledged_at - created_at)))::numeric, 1) AS max_ack_seconds
FROM alerts
WHERE created_at > now() - interval '7 days';

-- СРАВНЕНИЕ ДВУХ ИСТОЧНИКОВ ПУЛЬСА (PPG vs ЭКГ)
WITH hr_ppg AS (
    SELECT date_trunc('minute', ts) AS m, avg(value) AS val_ppg
    FROM readings WHERE sensor_id = 1 -- PPG
    GROUP BY m
),
hr_ecg AS (
    SELECT date_trunc('minute', ts) AS m, avg(value) AS val_ecg
    FROM readings WHERE sensor_id = 3 -- ЭКГ
    GROUP BY m
)
SELECT p.m AS minute,
       round(p.val_ppg::numeric, 1) AS ppg_bpm,
       round(e.val_ecg::numeric, 1) AS ecg_bpm,
       round(abs(p.val_ppg - e.val_ecg)::numeric, 1) AS diff
FROM hr_ppg p
JOIN hr_ecg e ON p.m = e.m
WHERE p.m > now() - interval '1 hour'
ORDER BY p.m DESC;

-- ТОП-5 САМЫХ ЧАСТЫХ ТИПОВ АЛЕРТОВ
SELECT s.type AS sensor_type,
       a.level,
       count(*) AS alert_count
FROM alerts a
JOIN sensors s ON s.id = a.sensor_id
GROUP BY s.type, a.level
ORDER BY alert_count DESC
LIMIT 5;