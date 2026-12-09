import logging

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    filters,
)

from .config import BOT_TOKEN
from .db import init_db

from .handlers import (
    start,
    menu_callback,
    receive_url,
    receive_qty,
    receive_txn,
    cancel,
    support_start,
    support_receive,
    admin,
    admin_commands,
    admin_buttons,
    URL,
    QTY,
    TXN,
    SUPPORT_TEXT,
)


logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)


def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN environment variable is missing."
        )

    init_db()

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .concurrent_updates(False)
        .build()
    )

    order_flow = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(
                menu_callback,
                pattern=r"^(buy_reel|buy_profile)$",
            )
        ],
        states={
            URL: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_url,
                )
            ],
            QTY: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_qty,
                )
            ],
            TXN: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_txn,
                )
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
        ],
        per_user=True,
        per_chat=True,
    )

    support_flow = ConversationHandler(
        entry_points=[
            CommandHandler("contact", support_start),
            CallbackQueryHandler(
                support_start,
                pattern=r"^contact$",
            ),
        ],
        states={
            SUPPORT_TEXT: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    support_receive,
                )
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
        ],
        per_user=True,
        per_chat=True,
    )

    app.add_handler(CommandHandler("start", start))

    app.add_handler(order_flow)
    app.add_handler(support_flow)

    app.add_handler(CommandHandler("admin", admin))

    app.add_handler(
        CommandHandler(
            [
                "stats",
                "pending",
                "orders",
                "featured",
                "help",
                "broadcast",
            ],
            admin_commands,
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            admin_buttons,
            pattern=r"^(adm_stats|adm_pending|adm_orders|adm_support|adm_broadcast|payok:[1-9][0-9]{0,9}|payno:[1-9][0-9]{0,9}|approve:[1-9][0-9]{0,9}|reject:[1-9][0-9]{0,9}|feature:[1-9][0-9]{0,9}|reply:[0-9]+)$",
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            menu_callback,
            pattern=r"^(my_orders|featured|contact)$",
        )
    )

    logger.info("INSTA BOOST HUB bot started.")

    app.run_polling(
        allowed_updates=["message", "callback_query"],
    )


if __name__ == "__main__":
    main()
