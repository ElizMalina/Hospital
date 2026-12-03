import asyncio
import sys
import httpx
from aiogram import Bot, Dispatcher, F
from aiogram.types import CallbackQuery
from aiogram.filters import Command
from app.config import settings

bot = Bot(token=settings.telegram_bot_token)
dp = Dispatcher()

API_BASE = "http://localhost:8000"

@dp.message(Command("start"))
async def cmd_start(message):
    await message.answer("👋 Бот мониторинга пациента запущен. Ожидайте тревог.")

@dp.callback_query(F.data.startswith("ack_") | F.data.startswith("resolve_"))
async def handle_alert_action(callback: CallbackQuery):
    """Обработка нажатий на inline-кнопки."""
    action, alert_id = callback.data.split("_")
    
    # Отправляем запрос
    url = f"{API_BASE}/api/alerts/{alert_id}/{action}"
    
    try:
        async with httpx.AsyncClient(trust_env=False) as client:
            url = f"http://127.0.0.1:8000/api/alerts/{alert_id}/{action}"
            print(f"[BOT] Отправляем запрос: POST {url}")

            resp = await client.post(url)
            
            if resp.status_code == 200:
                # Меняем текст сообщения, чтобы было видно, что обработано
                status_text = "ПРИНЯТ" if action == "ack" else "ЗАКРЫТ"
                user_name = callback.from_user.first_name

                # Если это было "Принять", оставляем только кнопку "Закрыть"
                if action == "ack":
                    new_keyboard = {
                        "inline_keyboard": [
                            [{"text": "🟢 Закрыть", "callback_data": f"resolve_{alert_id}"}]
                        ]
                    }
                else:
                    new_keyboard = None 
                
                # Убираем кнопки и дописываем статус
                await callback.message.edit_text(
                    text=f"{callback.message.text}\n\n✅ <b>Статус: {status_text}</b> (сделал {user_name})",
                    parse_mode="HTML",
                    reply_markup=new_keyboard
                )
                await callback.answer(f"Алерт {status_text.lower()}")
            else:
                error_text = f"Код {resp.status_code}: {resp.text}"
                print(f"[BOT ERROR] {error_text}")
                await callback.answer(f"Ошибка сервера: {error_text}", show_alert=True)

    except Exception as e:
        print(f"[BOT EXCEPTION] {e}")
        await callback.answer(f"Ошибка связи: {e}", show_alert=True)

async def main():
    print("[TG BOT] Бот запущен и слушает кнопки...")
    # Включаем polling
    await dp.start_polling(bot)

if __name__ == "__main__":
    if sys.platform.startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("\n[TG BOT] Остановлен")