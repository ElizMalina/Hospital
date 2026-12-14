import asyncio
import sys
import httpx
from aiogram import Bot, Dispatcher, F
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from app.config import settings

bot = Bot(token=settings.telegram_bot_token)
dp = Dispatcher()

API_BASE = "http://127.0.0.1:8000"


@dp.message(Command("start"))
async def cmd_start(message: Message):
    try:
        async with httpx.AsyncClient(trust_env=False) as client:
            res = await client.get(f"{API_BASE}/api/nurses")
            nurses = res.json()
    except Exception as e:
        await message.answer(f"Ошибка получения списка медсестёр: {e}")
        return

    if not nurses:
        await message.answer(
            "В системе пока нет медсестёр. Администратор должен добавить их через веб-интерфейс."
        )
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=n["full_name"], callback_data=f"nurse_{n['id']}")]
        for n in nurses
    ])
    await message.answer(
        "Выберите себя из списка, чтобы получать уведомления:",
        reply_markup=kb
    )


@dp.callback_query(F.data.startswith("nurse_"))
async def register_nurse(callback: CallbackQuery):
    nurse_id = int(callback.data.split("_")[1])
    chat_id = callback.from_user.id
    try:
        async with httpx.AsyncClient(trust_env=False) as client:
            res = await client.post(
                f"{API_BASE}/api/nurses/{nurse_id}/register",
                json={"telegram_chat_id": chat_id}
            )
            if res.status_code == 200:
                nurse = res.json()
                await callback.message.edit_text(
                    f"✅ Вы зарегистрированы как <b>{nurse['full_name']}</b>.\n"
                    f"Теперь вы будете получать уведомления о пациентах, к которым привязаны.",
                    parse_mode="HTML"
                )
                await callback.answer("Готово!")
            else:
                await callback.answer(f"Ошибка: {res.text}", show_alert=True)
    except Exception as e:
        await callback.answer(f"Сетевая ошибка: {e}", show_alert=True)


@dp.callback_query(F.data.startswith("ack_") | F.data.startswith("resolve_"))
async def handle_alert_action(callback: CallbackQuery):
    action, alert_id = callback.data.split("_")
    url = f"{API_BASE}/api/alerts/{alert_id}/{action}"
    try:
        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.post(url)
            if resp.status_code == 200:
                status_text = "ПРИНЯТ" if action == "ack" else "ЗАКРЫТ"
                user_name = callback.from_user.first_name
                await callback.message.edit_text(
                    text=f"{callback.message.text}\n\n✅ <b>Статус: {status_text}</b> (сделал {user_name})",
                    parse_mode="HTML"
                )
                await callback.answer(f"Алерт {status_text.lower()}")
            else:
                await callback.answer("Ошибка: возможно, алерт уже закрыт", show_alert=True)
    except Exception as e:
        await callback.answer(f"Ошибка связи: {e}", show_alert=True)


async def main():
    print("[TG BOT] Бот запущен. Отправьте /start в Telegram для регистрации.")
    await dp.start_polling(bot)


if __name__ == "__main__":
    if sys.platform.startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("\n[TG BOT] Остановлен")