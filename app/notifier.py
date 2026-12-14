import httpx
from app.config import settings
from app.db import pool


async def send_telegram_alert(alert_id: int, patient_id: int,
                              sensor_type: str, level: str, message: str) -> None:
    if not settings.telegram_bot_token:
        print("[TG] Токен не настроен — уведомление не отправлено.")
        return

    p = pool()
    row = await p.fetchrow("""
        SELECT n.full_name, n.telegram_chat_id
        FROM patients p
        JOIN nurses n ON n.id = p.nurse_id
        WHERE p.id = $1
    """, patient_id)

    if not row or not row["telegram_chat_id"]:
        print(f"[TG] Пациент id={patient_id}: медсестра не привязана или не зарегистрирована.")
        return

    chat_id = row["telegram_chat_id"]
    nurse_name = row["full_name"]

    icon = "🚨" if level == "critical" else "⚠️"
    text = (
        f"{icon} <b>Тревога: {level.upper()}</b>\n\n"
        f"<b>Пациент ID:</b> {patient_id}\n"
        f"<b>Датчик:</b> {sensor_type}\n"
        f"<b>Сообщение:</b> {message}\n"
        f"<b>ID алерта:</b> #{alert_id}\n"
        f"<b>Медсестра:</b> {nurse_name}"
    )

    reply_markup = {
        "inline_keyboard": [[
            {"text": "✅ Принять", "callback_data": f"ack_{alert_id}"},
            {"text": "🟢 Закрыть", "callback_data": f"resolve_{alert_id}"}
        ]]
    }

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "reply_markup": reply_markup,
    }
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, timeout=5.0)
            if resp.status_code != 200:
                print(f"[TG ERROR] {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"[TG ERROR] {e}")