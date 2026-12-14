import asyncio
import asyncpg
from app.notifier import send_telegram_alert

async def evaluate_reading(conn: asyncpg.Connection, sensor_id: int, value: float, reading_id: int) -> None:

    # Получаем информацию о датчике
    sensor = await conn.fetchrow(
        "SELECT patient_id, type FROM sensors WHERE id = $1", sensor_id
    )
    if not sensor:
        return

    # Получаем все пороги для этого датчика
    thresholds = await conn.fetch(
        "SELECT min_value, max_value, level, duration_sec FROM thresholds WHERE sensor_id = $1",
        sensor_id
    )

    for t in thresholds:
        is_violated = False
        
        # Проверка нижней границы
        if t["min_value"] is not None and value < t["min_value"]:
            is_violated = True
        # Проверка верхней границы
        elif t["max_value"] is not None and value > t["max_value"]:
            is_violated = True

        # Если нарушение есть, но требуется длительность
        if is_violated and t["duration_sec"] > 0:
            row = await conn.fetchrow(
                """
                SELECT count(*) AS bad_count
                FROM readings
                WHERE sensor_id = $1
                  AND ts > now() - make_interval(secs => $2)
                  AND (value < $3 OR value > $4)
                """,
                sensor_id, t["duration_sec"],
                t["min_value"] if t["min_value"] is not None else -9999,
                t["max_value"] if t["max_value"] is not None else 9999,
            )
        
            # Если нарушений больше, то алерт.
            expected_count = t["duration_sec"] / 2
            if row["bad_count"] < expected_count:
                continue  # Длительность не набралась, пропускаем

        if is_violated:
            # Формируем сообщение
            msg = f"Отклонение ({value}). Норма: "
            if t["min_value"] is not None and t["max_value"] is not None:
                msg += f"{t['min_value']} - {t['max_value']}"
            elif t["min_value"] is not None:
                msg += f"≥ {t['min_value']}"
            else:
                msg += f"≤ {t['max_value']}"

            # Дедупликация и вставка
            inserted = await conn.fetchval(
                """
                INSERT INTO alerts (patient_id, sensor_id, reading_id, level, message)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT DO NOTHING
                RETURNING id
                """,
                sensor["patient_id"], sensor_id, reading_id, t["level"], msg
            )
            
            # Отправка в Telegram.
            if inserted:
                print(f"[ALERT] Created {t['level']} for sensor {sensor_id}: {msg}")
                asyncio.create_task(
                    send_telegram_alert(
                        inserted,
                        sensor["patient_id"],
                        sensor["type"],
                        t["level"],
                        msg,
                    )
                )