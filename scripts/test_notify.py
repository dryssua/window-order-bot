import asyncio

from aiogram import Bot

from app.config import MANAGER_CHAT_ID, TELEGRAM_BOT_TOKEN


async def main():
    print("MANAGER_CHAT_ID =", repr(MANAGER_CHAT_ID))
    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    try:
        me = await bot.get_me()
        print("Бот:", "@" + me.username)
        await bot.send_message(int(MANAGER_CHAT_ID), "Тест уведомления менеджеру")
        print("Отправлено")
    except Exception as e:
        print(type(e).__name__ + ":", e)
    finally:
        await bot.session.close()


asyncio.run(main())
