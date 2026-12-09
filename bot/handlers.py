import re
from html import escape
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import (
    ContextTypes, ConversationHandler, CommandHandler, MessageHandler,
    CallbackQueryHandler, filters
)
from . import db
from .config import (ADMIN_ID, UPI_ID, REEL_PRICE, PROFILE_PRICE,
                     MAX_REELS, MAX_PROFILES, TELEGRAM_SUPPORT, INSTAGRAM_SUPPORT)
from .keyboards import main_menu, admin_order_buttons

KIND, URL, QTY, TXN = range(4)
SUPPORT_TEXT = 10

def is_admin(user_id):
    return user_id == ADMIN_ID

def safe_username(user):
    return f"@{user.username}" if user.username else f"User {user.id}"

def order_text(o):
    return (
        f"🆕 <b>ORDER #{o['id']}</b>\n"
        f"Type: <b>{o['kind'].title()}</b>\n"
        f"Customer: {safe_username(type('U', (), {'username': o['username'], 'id': o['user_id']})())}\n"
        f"User ID: <code>{o['user_id']}</code>\n"
        f"Instagram URL: {escape(o['instagram_url'])}\n"
        f"Quantity: {o['quantity']}\n"
        f"Amount: <b>₹{o['amount']}</b>\n"
        f"Transaction ID: <code>{escape(o['transaction_id'])}</code>\n"
        f"Payment: {o['payment_status']}\n"
        f"Promotion: {o['order_status']}"
    )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🖤 <b>INSTA BOOST HUB</b> 💗\n\n"
        "Promote your Instagram content through sponsored discovery.\n\n"
        f"🎬 Reel promotion: ₹{REEL_PRICE} each (1–{MAX_REELS})\n"
        f"👤 Profile promotion: ₹{PROFILE_PRICE} each (1–{MAX_PROFILES})\n\n"
        "Payments are manually checked by the admin. No artificial likes, "
        "followers or views are sold or guaranteed."
    )
    await update.message.reply_text(text, parse_mode="HTML", reply_markup=main_menu())

async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    if data in ("buy_reel", "buy_profile"):
        context.user_data.clear()
        context.user_data["kind"] = "reel" if data == "buy_reel" else "profile"
        await q.message.reply_text("Send the Instagram Reel/Profile URL:")
        return URL
    if data == "my_orders":
        rows = db.user_orders(q.from_user.id)
        if not rows:
            await q.message.reply_text("You don't have any orders yet.", reply_markup=main_menu())
        else:
            lines = ["📦 <b>Your latest orders</b>"]
            for o in rows:
                lines.append(f"#{o['id']} · {o['kind']} · ₹{o['amount']} · Payment: {o['payment_status']} · Promotion: {o['order_status']}")
            await q.message.reply_text("\n".join(lines), parse_mode="HTML", reply_markup=main_menu())
        return ConversationHandler.END
    if data == "featured":
        rows = db.featured_orders()
        if not rows:
            await q.message.reply_text("No featured profiles right now.", reply_markup=main_menu())
        else:
            lines = ["⭐ <b>Featured profiles</b>"]
            for o in rows:
                lines.append(f"• {o['instagram_url']}")
            await q.message.reply_text("\n".join(lines), parse_mode="HTML", reply_markup=main_menu(), disable_web_page_preview=True)
        return ConversationHandler.END
    if data == "contact":
        await q.message.reply_text(
            f"☎️ Contact Admin\nTelegram: {TELEGRAM_SUPPORT}\nInstagram: {INSTAGRAM_SUPPORT}",
            reply_markup=main_menu(), disable_web_page_preview=True
        )
        return ConversationHandler.END
    return ConversationHandler.END

async def receive_url(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    if not re.match(r"^https?://(www\.)?instagram\.com/", url, re.I):
        await update.message.reply_text("Please send a valid Instagram URL beginning with https://www.instagram.com/")
        return URL
    context.user_data["url"] = url
    await update.message.reply_text(
        f"How many {'reels' if context.user_data['kind']=='reel' else 'profile promotions'}? "
        f"(1–{MAX_REELS if context.user_data['kind']=='reel' else MAX_PROFILES})"
    )
    return QTY

async def receive_qty(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        qty = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("Enter a whole number.")
        return QTY
    kind = context.user_data["kind"]
    maximum = MAX_REELS if kind == "reel" else MAX_PROFILES
    if not 1 <= qty <= maximum:
        await update.message.reply_text(f"Quantity must be between 1 and {maximum}.")
        return QTY
    amount = qty * (REEL_PRICE if kind == "reel" else PROFILE_PRICE)
    context.user_data["qty"] = qty
    context.user_data["amount"] = amount
    await update.message.reply_text(
        f"💳 <b>Payment details</b>\n\n"
        f"UPI ID: <code>{UPI_ID}</code>\n"
        f"Quantity: {qty}\nTotal: <b>₹{amount}</b>\n\n"
        "Pay using your UPI app. Then send the UPI transaction/reference ID here.\n"
        "Do not send your UPI PIN or OTP.",
        parse_mode="HTML"
    )
    return TXN

async def receive_txn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txn = update.message.text.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,80}", txn):
        await update.message.reply_text("That transaction ID format looks invalid. Send the UPI reference/transaction ID (6–80 letters/numbers).")
        return TXN
    kind = context.user_data["kind"]
    try:
        order_id = db.create_order(
            update.effective_user.id,
            update.effective_user.username,
            update.effective_chat.id,
            kind, context.user_data["url"], context.user_data["qty"],
            context.user_data["amount"], txn
        )
    except Exception as exc:
        if "UNIQUE" in str(exc).upper():
            await update.message.reply_text("This transaction ID has already been submitted. Please contact admin if this is an error.", reply_markup=main_menu())
            return ConversationHandler.END
        raise
    o = db.get_order(order_id)
    await update.message.reply_text(
        f"✅ Order submitted!\nOrder ID: #{order_id}\nPayment status: Pending verification.\n"
        "Admin will verify your payment and update your order.",
        reply_markup=main_menu()
    )
    try:
        await context.bot.send_message(
            ADMIN_ID, order_text(o), parse_mode="HTML",
            reply_markup=admin_order_buttons(order_id), disable_web_page_preview=True
        )
    except Exception:
        await update.message.reply_text("Your order is saved. Admin notification could not be delivered right now.")
    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Cancelled.", reply_markup=main_menu())
    return ConversationHandler.END

async def support_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.message.reply_text(
            "Send your message to admin. Don't include passwords, UPI PINs or OTPs."
        )
    else:
        await update.message.reply_text(
            "Send your message to admin. Don't include passwords, UPI PINs or OTPs."
        )
    return SUPPORT_TEXT


async def support_receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw_message = update.message.text or ""
    msg = raw_message.strip()

    if not msg:
        await update.message.reply_text("Please send a message.")
        return SUPPORT_TEXT

    if len(msg) > 2000:
        await update.message.reply_text("Message is too long. Maximum 2000 characters.")
        return SUPPORT_TEXT

    user = update.effective_user
    mid = db.save_support(user.id, user.username, msg)

    await update.message.reply_text(
        f"Message sent to admin. Ticket #{mid}.",
        reply_markup=main_menu()
    )

    safe_msg = escape(msg)
    safe_name = escape(safe_username(user))

    await context.bot.send_message(
        ADMIN_ID,
        f"☎️ <b>SUPPORT TICKET #{mid}</b>\n"
        f"From: {safe_name}\n"
        f"User ID: <code>{user.id}</code>\n\n"
        f"{safe_msg}",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(
                "Reply",
                callback_data=f"reply:{user.id}"
            )
        ]])
    )

    return ConversationHandler.END

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Admin only.")
        return
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📥 Pending", callback_data="adm_pending"),
         InlineKeyboardButton("📊 Stats", callback_data="adm_stats")],
        [InlineKeyboardButton("📋 Recent Orders", callback_data="adm_orders"),
         InlineKeyboardButton("☎️ Support Messages", callback_data="adm_support")],
        [InlineKeyboardButton("📣 Broadcast", callback_data="adm_broadcast")]
    ])
    await update.message.reply_text("🛠 <b>INSTA BOOST HUB ADMIN</b>", parse_mode="HTML", reply_markup=keyboard)

async def admin_commands(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Admin only.")
        return
    cmd = update.message.text.split()[0].lower()
    if cmd == "/stats":
        s = db.stats()
        await update.message.reply_text(
            f"📊 <b>Statistics</b>\nOrders: {s['total'] or 0}\nPending: {s['pending'] or 0}\n"
            f"Approved: {s['approved'] or 0}\nVerified revenue: ₹{s['verified_revenue'] or 0}",
            parse_mode="HTML"
        )
    elif cmd in ("/pending", "/orders"):
        rows = db.list_orders(25, "pending" if cmd == "/pending" else None)
        if not rows:
            await update.message.reply_text("No orders found.")
        for o in rows:
            await update.message.reply_text(order_text(o), parse_mode="HTML",
                reply_markup=admin_order_buttons(o["id"]), disable_web_page_preview=True)
    elif cmd == "/featured":
        rows = db.featured_orders()
        await update.message.reply_text("\n".join(o["instagram_url"] for o in rows) or "No featured profiles.")
    elif cmd == "/help":
        await update.message.reply_text("/admin /stats /pending /orders /featured /broadcast")
    elif cmd == "/broadcast":
        if not context.args:
            await update.message.reply_text("Usage: /broadcast Your announcement text")
            return
        await update.message.reply_text("Broadcast requires a customer opt-in list. This starter version doesn't send bulk messages; use an approved announcement channel to avoid unsolicited messaging.")

async def admin_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not is_admin(q.from_user.id):
        await q.answer("Admin only.", show_alert=True)
        return
    await q.answer()
    data = q.data
    if data == "adm_stats":
        s = db.stats()
        await q.message.reply_text(f"Orders: {s['total'] or 0} | Pending: {s['pending'] or 0} | Approved: {s['approved'] or 0} | Verified revenue: ₹{s['verified_revenue'] or 0}")
        return
    if data == "adm_pending":
        rows = db.list_orders(25, "pending")
        if not rows:
            await q.message.reply_text("No pending orders.")
        for o in rows:
            await q.message.reply_text(order_text(o), parse_mode="HTML", reply_markup=admin_order_buttons(o["id"]), disable_web_page_preview=True)
        return
    if data == "adm_orders":
        rows = db.list_orders(25)
        if not rows:
            await q.message.reply_text("No orders yet.")
        for o in rows:
            await q.message.reply_text(order_text(o), parse_mode="HTML", reply_markup=admin_order_buttons(o["id"]), disable_web_page_preview=True)
        return
    if data == "adm_support":
        rows = db.list_support()
        if not rows:
            await q.message.reply_text("No support messages.")
        for m in rows:
            await q.message.reply_text(f"Ticket #{m['id']} · User {m['user_id']} · {m['username'] or 'no username'}\n{m['message']}")
        return
    if data.startswith("reply:"):
        await q.message.reply_text("Reply using: /reply USER_ID your message")
        return
    if data.startswith("payok:"):
        oid = int(data.split(":")[1]); o = db.get_order(oid)
        if not o: await q.message.reply_text("Order not found."); return
        db.update_order(oid, payment_status="verified")
        await q.message.reply_text(f"Payment for order #{oid} marked VERIFIED. Now review and approve the promotion.")
        await context.bot.send_message(o["chat_id"], f"💳 Payment for order #{oid} has been verified. Promotion is awaiting admin approval.")
    elif data.startswith("payno:"):
        oid = int(data.split(":")[1]); o = db.get_order(oid)
        if not o: await q.message.reply_text("Order not found."); return
        db.update_order(oid, payment_status="rejected", order_status="rejected")
        await q.message.reply_text(f"Payment for order #{oid} rejected.")
        await context.bot.send_message(o["chat_id"], f"❌ Payment for order #{oid} could not be verified. Contact {TELEGRAM_SUPPORT}.")
    elif data.startswith("approve:"):
        oid = int(data.split(":")[1]); o = db.get_order(oid)
        if not o: await q.message.reply_text("Order not found."); return
        if o["payment_status"] != "verified":
            await q.message.reply_text("Verify payment first."); return
        db.update_order(oid, order_status="approved", featured=1 if o["kind"] == "profile" else 0)
        await q.message.reply_text(f"Order #{oid} approved.")
        await context.bot.send_message(o["chat_id"], f"🎉 Your promotion order #{oid} has been approved.")
    elif data.startswith("reject:"):
        oid = int(data.split(":")[1]); o = db.get_order(oid)
        if not o: await q.message.reply_text("Order not found."); return
        db.update_order(oid, order_status="rejected", featured=0)
        await q.message.reply_text(f"Order #{oid} rejected.")
        await context.bot.send_message(o["chat_id"], f"Your promotion order #{oid} was rejected. Contact {TELEGRAM_SUPPORT}.")
    elif data.startswith("feature:"):
        oid = int(data.split(":")[1]); o = db.get_order(oid)
        if not o: await q.message.reply_text("Order not found."); return
        if o["kind"] != "profile" or o["order_status"] != "approved":
            await q.message.reply_text("Only approved profile promotions can be featured."); return
        db.update_order(oid, featured=0 if o["featured"] else 1)
        await q.message.reply_text("Featured status updated.")
    elif data == "adm_broadcast":
        await q.message.reply_text("Broadcast is disabled in this starter build to prevent unsolicited messages. Use an opt-in channel.")
