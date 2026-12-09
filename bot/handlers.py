
import re
from html import escape
from urllib.parse import urlsplit

from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
)

from . import db
from .config import (
    ADMIN_ID,
    UPI_ID,
    REEL_PRICE,
    PROFILE_PRICE,
    MAX_REELS,
    MAX_PROFILES,
    TELEGRAM_SUPPORT,
    INSTAGRAM_SUPPORT,
)
from .keyboards import main_menu, admin_order_buttons


KIND, URL, QTY, TXN = range(4)
SUPPORT_TEXT = 10

TRANSACTION_PATTERN = re.compile(r"^[A-Za-z0-9_-]{6,80}$")
ORDER_CALLBACK_PATTERN = re.compile(
    r"^(payok|payno|approve|reject|feature):([1-9][0-9]{0,9})$"
)


def is_admin(user_id):
    return user_id == ADMIN_ID


def safe_username(user):
    if user.username:
        return "@" + escape(user.username)
    return f"User {user.id}"


def valid_instagram_url(value):
    if not value or len(value) > 500:
        return False

    try:
        parsed = urlsplit(value.strip())

        if parsed.scheme != "https":
            return False

        if parsed.hostname not in (
            "instagram.com",
            "www.instagram.com",
        ):
            return False

        if parsed.username or parsed.password:
            return False

        if parsed.port not in (None, 443):
            return False

        if not parsed.path or parsed.path == "/":
            return False

        return True

    except ValueError:
        return False


def order_text(order):
    username = escape(str(order["username"] or ""))
    if not username:
        username = f"User {order['user_id']}"
    else:
        username = "@" + username

    return (
        f"🆕 <b>ORDER #{order['id']}</b>\n"
        f"Type: <b>{escape(order['kind'].title())}</b>\n"
        f"Customer: {username}\n"
        f"User ID: <code>{order['user_id']}</code>\n"
        f"Instagram URL: {escape(order['instagram_url'])}\n"
        f"Quantity: {order['quantity']}\n"
        f"Amount: <b>₹{order['amount']}</b>\n"
        f"Transaction ID: <code>{escape(order['transaction_id'])}</code>\n"
        f"Payment: <b>{escape(order['payment_status'])}</b>\n"
        f"Promotion: <b>{escape(order['order_status'])}</b>"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return ConversationHandler.END

    text = (
        "🖤 <b>INSTA BOOST HUB</b> 💗\n\n"
        "Promote your Instagram content through sponsored discovery.\n\n"
        f"🎬 Reel promotion: ₹{REEL_PRICE} each "
        f"(1–{MAX_REELS})\n"
        f"👤 Profile promotion: ₹{PROFILE_PRICE} each "
        f"(1–{MAX_PROFILES})\n\n"
        "Payments are manually checked by the admin.\n"
        "No artificial likes, followers or views are sold or guaranteed."
    )

    await update.message.reply_text(
        text,
        parse_mode="HTML",
        reply_markup=main_menu(),
    )


async def menu_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data in ("buy_reel", "buy_profile"):
        context.user_data.clear()
        context.user_data["kind"] = (
            "reel" if data == "buy_reel" else "profile"
        )

        await query.message.reply_text(
            "Send your Instagram Reel/Profile URL."
        )
        return URL

    if data == "my_orders":
        rows = db.user_orders(query.from_user.id)

        if not rows:
            await query.message.reply_text(
                "You don't have any orders yet.",
                reply_markup=main_menu(),
            )
            return ConversationHandler.END

        lines = ["📦 <b>Your latest orders</b>"]

        for order in rows:
            lines.append(
                f"#{order['id']} · {escape(order['kind'])} · "
                f"₹{order['amount']} · "
                f"Payment: {escape(order['payment_status'])} · "
                f"Promotion: {escape(order['order_status'])}"
            )

        await query.message.reply_text(
            "\n".join(lines),
            parse_mode="HTML",
            reply_markup=main_menu(),
        )
        return ConversationHandler.END

    if data == "featured":
        rows = db.featured_orders()

        if not rows:
            await query.message.reply_text(
                "No featured profiles right now.",
                reply_markup=main_menu(),
            )
            return ConversationHandler.END

        lines = ["⭐ <b>Featured profiles</b>"]

        for order in rows:
            lines.append(escape(order["instagram_url"]))

        await query.message.reply_text(
            "\n".join(lines),
            parse_mode="HTML",
            reply_markup=main_menu(),
            disable_web_page_preview=True,
        )
        return ConversationHandler.END

    if data == "contact":
        await query.message.reply_text(
            "☎️ Contact Admin\n"
            f"Telegram: {TELEGRAM_SUPPORT}\n"
            f"Instagram: {INSTAGRAM_SUPPORT}",
            reply_markup=main_menu(),
            disable_web_page_preview=True,
        )
        return ConversationHandler.END

    return ConversationHandler.END


async def receive_url(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not update.message or not update.message.text:
        await update.effective_message.reply_text(
            "Please send a text URL."
        )
        return URL

    kind = context.user_data.get("kind")

    if kind not in ("reel", "profile"):
        await update.message.reply_text(
            "Please start again using /start.",
            reply_markup=main_menu(),
        )
        context.user_data.clear()
        return ConversationHandler.END

    url = update.message.text.strip()

    if not valid_instagram_url(url):
        await update.message.reply_text(
            "Please send a valid Instagram HTTPS URL.\n"
            "Example: https://www.instagram.com/username/"
        )
        return URL

    context.user_data["url"] = url

    maximum = MAX_REELS if kind == "reel" else MAX_PROFILES
    label = "reels" if kind == "reel" else "profile promotions"

    await update.message.reply_text(
        f"How many {label}?\n"
        f"Enter a number between 1 and {maximum}."
    )

    return QTY


async def receive_qty(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not update.message or not update.message.text:
        return QTY

    kind = context.user_data.get("kind")

    if kind not in ("reel", "profile"):
        await update.message.reply_text(
            "Session expired. Please start again with /start."
        )
        context.user_data.clear()
        return ConversationHandler.END

    try:
        quantity = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text(
            "Enter a whole number."
        )
        return QTY

    maximum = MAX_REELS if kind == "reel" else MAX_PROFILES

    if not 1 <= quantity <= maximum:
        await update.message.reply_text(
            f"Quantity must be between 1 and {maximum}."
        )
        return QTY

    price = REEL_PRICE if kind == "reel" else PROFILE_PRICE
    amount = quantity * price

    context.user_data["qty"] = quantity
    context.user_data["amount"] = amount

    await update.message.reply_text(
        "💳 <b>Payment details</b>\n\n"
        f"UPI ID: <code>{escape(UPI_ID)}</code>\n"
        f"Quantity: {quantity}\n"
        f"Total: <b>₹{amount}</b>\n\n"
        "Pay using your UPI app.\n"
        "Then send your UPI transaction/reference ID here.\n\n"
        "Never send your UPI PIN or OTP.",
        parse_mode="HTML",
    )

    return TXN


async def receive_txn(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not update.message or not update.message.text:
        return TXN

    txn = update.message.text.strip()

    if not TRANSACTION_PATTERN.fullmatch(txn):
        await update.message.reply_text(
            "Transaction ID format looks invalid.\n"
            "Send 6–80 letters, numbers, underscores or hyphens."
        )
        return TXN

    required = ("kind", "url", "qty", "amount")

    if any(key not in context.user_data for key in required):
        await update.message.reply_text(
            "Your session expired. Please start again with /start.",
            reply_markup=main_menu(),
        )
        context.user_data.clear()
        return ConversationHandler.END

    try:
        order_id = db.create_order(
            update.effective_user.id,
            update.effective_user.username,
            update.effective_chat.id,
            context.user_data["kind"],
            context.user_data["url"],
            context.user_data["qty"],
            context.user_data["amount"],
            txn,
        )

    except Exception as exc:
        if "UNIQUE" in str(exc).upper():
            await update.message.reply_text(
                "This transaction ID has already been submitted.\n"
                "Contact admin if you believe this is an error.",
                reply_markup=main_menu(),
            )
            context.user_data.clear()
            return ConversationHandler.END

        raise

    order = db.get_order(order_id)

    await update.message.reply_text(
        "✅ Order submitted!\n"
        f"Order ID: #{order_id}\n"
        "Payment status: Pending verification.\n\n"
        "Admin will manually verify the payment.",
        reply_markup=main_menu(),
    )

    try:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=order_text(order),
            parse_mode="HTML",
            reply_markup=admin_order_buttons(order_id),
            disable_web_page_preview=True,
        )
    except Exception:
        await update.message.reply_text(
            "Your order is saved, but admin notification "
            "could not be delivered. Please contact support."
        )

    context.user_data.clear()
    return ConversationHandler.END


async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    context.user_data.clear()

    if update.message:
        await update.message.reply_text(
            "Cancelled.",
            reply_markup=main_menu(),
        )

    return ConversationHandler.END


async def support_start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.message.reply_text(
            "Send your message to admin.\n"
            "Do not include passwords, UPI PINs or OTPs."
        )
    elif update.message:
        await update.message.reply_text(
            "Send your message to admin.\n"
            "Do not include passwords, UPI PINs or OTPs."
        )

    return SUPPORT_TEXT


async def support_receive(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not update.message or not update.message.text:
        await update.effective_message.reply_text(
            "Please send a text message."
        )
        return SUPPORT_TEXT

    msg = update.message.text.strip()

    if not msg:
        await update.message.reply_text(
            "Please send a message."
        )
        return SUPPORT_TEXT

    if len(msg) > 2000:
        await update.message.reply_text(
            "Message is too long. Maximum 2000 characters."
        )
        return SUPPORT_TEXT

    user = update.effective_user

    ticket_id = db.save_support(
        user.id,
        user.username,
        msg,
    )

    await update.message.reply_text(
        f"Message saved. Ticket #{ticket_id}.",
        reply_markup=main_menu(),
    )

    safe_message = escape(msg)
    safe_name = safe_username(user)

    try:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                f"☎️ <b>SUPPORT TICKET #{ticket_id}</b>\n"
                f"From: {safe_name}\n"
                f"User ID: <code>{user.id}</code>\n\n"
                f"{safe_message}"
            ),
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "Reply",
                    callback_data=f"reply:{user.id}",
                )
            ]]),
        )
    except Exception:
        await update.message.reply_text(
            "Ticket is saved, but admin notification failed. "
            "Please contact support."
        )

    return ConversationHandler.END


async def admin(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Admin only.")
        return

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📥 Pending",
                callback_data="adm_pending",
            ),
            InlineKeyboardButton(
                "📊 Stats",
                callback_data="adm_stats",
            ),
        ],
        [
            InlineKeyboardButton(
                "📋 Recent Orders",
                callback_data="adm_orders",
            ),
            InlineKeyboardButton(
                "☎️ Support Messages",
                callback_data="adm_support",
            ),
        ],
        [
            InlineKeyboardButton(
                "📣 Broadcast",
                callback_data="adm_broadcast",
            ),
        ],
    ])

    await update.message.reply_text(
        "🛠 <b>INSTA BOOST HUB ADMIN</b>",
        parse_mode="HTML",
        reply_markup=keyboard,
    )


async def admin_commands(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Admin only.")
        return

    command = update.message.text.split()[0].lower()

    if command == "/stats":
        stats = db.stats()

        await update.message.reply_text(
            "📊 <b>Statistics</b>\n"
            f"Orders: {stats['total']}\n"
            f"Pending: {stats['pending']}\n"
            f"Approved: {stats['approved']}\n"
            f"Verified revenue: ₹{stats['verified_revenue']}",
            parse_mode="HTML",
        )

    elif command in ("/pending", "/orders"):
        status = "pending" if command == "/pending" else None
        rows = db.list_orders(25, status)

        if not rows:
            await update.message.reply_text("No orders found.")
            return

        for order in rows:
            await update.message.reply_text(
                order_text(order),
                parse_mode="HTML",
                reply_markup=admin_order_buttons(order["id"]),
                disable_web_page_preview=True,
            )

    elif command == "/featured":
        rows = db.featured_orders()

        if not rows:
            await update.message.reply_text(
                "No featured profiles."
            )
            return

        lines = [
            escape(order["instagram_url"])
            for order in rows
        ]

        await update.message.reply_text(
            "\n".join(lines),
            disable_web_page_preview=True,
        )

    elif command == "/help":
        await update.message.reply_text(
            "/admin\n"
            "/stats\n"
            "/pending\n"
            "/orders\n"
            "/featured\n"
            "/broadcast"
        )

    elif command == "/broadcast":
        await update.message.reply_text(
            "Broadcast is disabled in this starter build. "
            "Use an opt-in announcement channel instead."
        )


async def admin_buttons(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query

    if not is_admin(query.from_user.id):
        await query.answer(
            "Admin only.",
            show_alert=True,
        )
        return

    await query.answer()
    data = query.data

    if data == "adm_stats":
        stats = db.stats()

        await query.message.reply_text(
            f"Orders: {stats['total']} | "
            f"Pending: {stats['pending']} | "
            f"Approved: {stats['approved']} | "
            f"Verified revenue: ₹{stats['verified_revenue']}"
        )
        return

    if data == "adm_pending":
        rows = db.list_orders(25, "pending")

        if not rows:
            await query.message.reply_text(
                "No pending orders."
            )
            return

        for order in rows:
            await query.message.reply_text(
                order_text(order),
                parse_mode="HTML",
                reply_markup=admin_order_buttons(order["id"]),
                disable_web_page_preview=True,
            )
        return

    if data == "adm_orders":
        rows = db.list_orders(25)

        if not rows:
            await query.message.reply_text(
                "No orders yet."
            )
            return

        for order in rows:
            await query.message.reply_text(
                order_text(order),
                parse_mode="HTML",
                reply_markup=admin_order_buttons(order["id"]),
                disable_web_page_preview=True,
            )
        return

    if data == "adm_support":
        rows = db.list_support()

        if not rows:
            await query.message.reply_text(
                "No support messages."
            )
            return

        for message in rows:
            safe_name = escape(
                str(message["username"] or "No username")
            )
            safe_text = escape(message["message"])

            await query.message.reply_text(
                f"Ticket #{message['id']}\n"
                f"User ID: {message['user_id']}\n"
                f"Username: {safe_name}\n\n"
                f"{safe_text}",
                parse_mode="HTML",
            )
        return

    if data == "adm_broadcast":
        await query.message.reply_text(
            "Broadcast is disabled. Use an opt-in announcement channel."
        )
        return

    if data.startswith("reply:"):
        await query.message.reply_text(
            "Reply feature is not enabled in this version."
        )
        return

    match = ORDER_CALLBACK_PATTERN.fullmatch(data)

    if not match:
        await query.message.reply_text(
            "Invalid or unsupported action."
        )
        return

    action, order_id_text = match.groups()
    order_id = int(order_id_text)

    order = db.get_order(order_id)

    if not order:
        await query.message.reply_text("Order not found.")
        return

    if action == "payok":
        changed = db.verify_payment(order_id)

        if not changed:
            await query.message.reply_text(
                "Payment is not pending. Check the current order status."
            )
            return

        await query.message.reply_text(
            f"Payment for order #{order_id} marked VERIFIED.\n"
            "Now review and approve the promotion."
        )

        await context.bot.send_message(
            order["chat_id"],
            f"💳 Payment for order #{order_id} has been verified. "
            "Promotion is awaiting admin approval.",
        )

    elif action == "payno":
        changed = db.reject_payment(order_id)

        if not changed:
            await query.message.reply_text(
                "Payment is no longer pending."
            )
            return

        await query.message.reply_text(
            f"Payment for order #{order_id} rejected."
        )

        await context.bot.send_message(
            order["chat_id"],
            f"❌ Payment for order #{order_id} could not be verified. "
            f"Contact {TELEGRAM_SUPPORT}.",
        )

    elif action == "approve":
        changed = db.approve_order(order_id)

        if not changed:
            await query.message.reply_text(
                "Cannot approve this order. Verify payment first "
                "and check whether the order is still pending."
            )
            return

        await query.message.reply_text(
            f"Order #{order_id} approved."
        )

        await context.bot.send_message(
            order["chat_id"],
            f"🎉 Your promotion order #{order_id} has been approved.",
        )

    elif action == "reject":
        changed = db.reject_order(order_id)

        if not changed:
            await query.message.reply_text(
                "This order is no longer pending."
            )
            return

        await query.message.reply_text(
            f"Order #{order_id} rejected."
        )

        await context.bot.send_message(
            order["chat_id"],
            f"Your promotion order #{order_id} was rejected. "
            f"Contact {TELEGRAM_SUPPORT}.",
        )

    elif action == "feature":
        featured = db.toggle_featured(order_id)

        if featured is None:
            await query.message.reply_text(
                "Only approved profile promotions can be featured."
            )
            return

        status = "Featured ⭐" if featured else "Removed from featured"

        await query.message.reply_text(
            f"Order #{order_id}: {status}."
        )
