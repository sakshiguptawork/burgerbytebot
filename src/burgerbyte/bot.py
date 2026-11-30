"""Application factory and CLI entry point for BurgerByte Bot."""

from __future__ import annotations

from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from burgerbyte.config import get_bot_token
from burgerbyte.database import init_db
from burgerbyte.handlers import (
    button_click,
    clear_cart_command,
    handle_combos,
    handle_contact,
    handle_fallback,
    handle_hours,
    handle_menu,
    help_command,
    promo_command,
    show_cart,
    show_orders,
    start,
)


def build_application(
    token: str | None = None, database_url: str | None = None
) -> Application:
    """Construct and configure the Telegram Bot Application."""
    bot_token = token or get_bot_token()
    db_engine, session_factory = init_db(database_url)

    app = ApplicationBuilder().token(bot_token).build()
    app.bot_data["db_engine"] = db_engine
    app.bot_data["session_factory"] = session_factory

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", handle_menu))
    app.add_handler(CommandHandler("combos", handle_combos))
    app.add_handler(CommandHandler("showcart", show_cart))
    app.add_handler(CommandHandler("orders", show_orders))
    app.add_handler(CommandHandler("promo", promo_command))
    app.add_handler(CommandHandler("clear", clear_cart_command))
    app.add_handler(CommandHandler("help", help_command))

    # Reply Keyboard Buttons
    app.add_handler(MessageHandler(filters.Regex("^Menu$"), handle_menu))
    app.add_handler(MessageHandler(filters.Regex("^Combos$"), handle_combos))
    app.add_handler(MessageHandler(filters.Regex("^Cart$"), show_cart))
    app.add_handler(MessageHandler(filters.Regex("^Orders$"), show_orders))
    app.add_handler(MessageHandler(filters.Regex("^Contact$"), handle_contact))
    app.add_handler(MessageHandler(filters.Regex("^Hours$"), handle_hours))

    # Inline Callbacks
    app.add_handler(CallbackQueryHandler(button_click))

    # Catch-all (must be last)
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_fallback))

    return app


def main() -> None:
    """Run the BurgerByte bot via long polling."""
    print("Bot is running...")
    application = build_application()
    application.run_polling()


if __name__ == "__main__":
    main()
