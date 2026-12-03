# Hospital

## Backend

    python -m venv .venv
    .venv\Scripts\activate         # Windows
    source .venv/bin/activate      # Linux

    pip install -r requirements.txt
    cp .env.example .env

    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Swagger: http://localhost:8000/docs
Health:  http://localhost:8000/api/health


## Симулятор

Шлёт в backend показания sensor_id=3 (ЭКГ-пульс, раз в 1 сек) и
sensor_id=4 (температура, раз в 10 сек).

    python simulator.py                                            # норма + случайные эпизоды
    python simulator.py --scenario bradycardia --duration 60       # принудительная брадикардия 40.0–50.0 bpm
    python simulator.py --hr-scenario pause --temp-scenario fever  # пауза в ритме (0.0 имитация остановки сердца) + лихорадка (температура 38.5–39.5 °C)
    python simulator.py --url http://172.20.10.4:8000/api/readings # мобильный интернет 


## Аналитика
- `db/queries.sql` — набор SQL-запросов для защиты.
- `EXPLAIN ANALYZE` показывает использование индекса `idx_readings_sensor_ts` для быстрого поиска последних данных.
- API: `/api/stats/hourly`, `/api/stats/reaction`, `/api/stats/compare-hr`.


## Дашборд
После запуска backend и симулятора откройте: http://localhost:8000/
Интерфейс обновляется автоматически (polling каждые 2-5 секунд).

## Telegram-бот
1. Бот @my_training_hospital_monitor_bot.
2. Запустите backend. `.venv\Scripts\activate
                       uvicorn app.main:app --reload --host 0.0.0.0 --port 8000  `
4. Запустите бота: `python bot.py`.
5. Запустите симулятор: `python simulator.py --scenario bradycardia`.
