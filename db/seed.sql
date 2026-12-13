--1. Пациент
INSERT INTO patients (code, last_name, first_name, middle_name, age, bed) VALUES ('P-001', 'Иванов', 'Иван','Иванович', 67, '101-A');

--2. Датчики. sensor_id 1..4 распределяются в порядке вставки.
INSERT INTO sensors (patient_id, type, unit)
SELECT id, t.type, t.unit
FROM patients,
     (VALUES
        ('heart_rate_ppg', 'bpm'),
        ('spo2',           '%'),
        ('heart_rate_ecg', 'bpm'),
        ('temperature',    '°C')
     ) AS t(type, unit)
WHERE patients.code = 'P-001';

--3. Пороги. 
INSERT INTO thresholds (sensor_id, min_value, max_value, level, duration_sec)
SELECT id, 50, 120, 'critical', 0 FROM sensors WHERE type = 'heart_rate_ppg'
UNION ALL
SELECT id, 50, 120, 'critical', 0 FROM sensors WHERE type = 'heart_rate_ecg'
UNION ALL
SELECT id, 90, 100, 'critical', 0 FROM sensors WHERE type = 'spo2'
UNION ALL
SELECT id, NULL, 38.0, 'warning',  600 FROM sensors WHERE type = 'temperature'
UNION ALL
SELECT id, NULL, 39.0, 'critical', 0   FROM sensors WHERE type = 'temperature';