import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from bot.app.config import bot_settings
from bot.app.handlers import sender, expert, consent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_bot_app() -> tuple[Bot, Dispatcher]:
    bot = Bot(token=bot_settings.TELEGRAM_BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(sender.router)
    dp.include_router(expert.router)
    dp.include_router(consent.router)
    return bot, dp


async def main():
    logger.info("Initializing Telegram Bot...")

    if not bot_settings.TELEGRAM_BOT_TOKEN or "placeholder" in bot_settings.TELEGRAM_BOT_TOKEN:
        logger.warning(
            "Placeholder bot token detected (TELEGRAM_BOT_TOKEN). "
            "Bot service is idling peacefully until a valid token from @BotFather is provided in .env."
        )
        while True:
            await asyncio.sleep(3600)

    bot, dp = create_bot_app()

    if bot_settings.WEBHOOK_URL and not bot_settings.POLLING_MODE:
        from aiohttp import web
        from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

        webhook_url = f"{bot_settings.WEBHOOK_URL.rstrip('/')}{bot_settings.WEBHOOK_PATH}"
        logger.info("Configuring Telegram webhook mode at %s", webhook_url)
        await bot.set_webhook(
            url=webhook_url,
            secret_token=bot_settings.TELEGRAM_WEBHOOK_SECRET or None,
            drop_pending_updates=True,
        )

        app = web.Application()
        webhook_requests_handler = SimpleRequestHandler(
            dispatcher=dp,
            bot=bot,
            secret_token=bot_settings.TELEGRAM_WEBHOOK_SECRET or None,
        )
        webhook_requests_handler.register(app, path=bot_settings.WEBHOOK_PATH)
        setup_application(app, dp, bot=bot)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, host="0.0.0.0", port=8088)
        await site.start()
        logger.info("Telegram Webhook server successfully started on port 8088.")
        try:
            await asyncio.Event().wait()
        finally:
            await runner.cleanup()
            await bot.session.close()
    else:
        try:
            logger.info("Starting Telegram bot long-polling mode...")
            await bot.delete_webhook(drop_pending_updates=True)
            await dp.start_polling(bot)
        finally:
            await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())

