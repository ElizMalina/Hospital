import httpx
from app.config import settings

async def send_telegram_alert(alert_id: int, sensor_type: str, level: str, message: str) -> None:
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        print("[TG] Токен или Chat ID не настроены, пропускаем отправку.")
        return

    # Форматируем текст. Используем HTML-разметку Telegram.
    icon = "🚨" if level == "critical" else "⚠️"
    text = (
        f"{icon} <b>Тревога: {level.upper()}</b>\n\n"
        f"<b>Пациент:</b> P-001\n"
        f"<b>Датчик:</b> {sensor_type}\n"
        f"<b>Сообщение:</b> {message}\n"
        f"<b>ID алерта:</b> #{alert_id}"
    )

    # Кнопки
    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "✅ Принять", "callback_data": f"ack_{alert_id}"},
                {"text": "🟢 Закрыть", "callback_data": f"resolve_{alert_id}"}
            ]
        ]
    }

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    payload = {
        "chat_id": settings.telegram_chat_id,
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
        print(f"[TG ERROR] Не удалось отправить сообщение: {e}")