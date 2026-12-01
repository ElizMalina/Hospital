## База данных

Postgres 16 в Docker:

    docker compose up -d

Схема и seed:

    psql -h localhost -U postgres -d hospital -f db/schema.sql
    psql -h localhost -U postgres -d hospital -f db/seed.sql

Или в DBeaver: Alt+X.

### Датчики P-001

| sensor_id | type | unit | Источник |
|---|---|---|---|
| 1 | heart_rate_ppg | bpm | STM32 (MAX30102) |
| 2 | spo2 | % | STM32 (MAX30102) |
| 3 | heart_rate_ecg | bpm | Симулятор |
| 4 | temperature | °C | Симулятор |
