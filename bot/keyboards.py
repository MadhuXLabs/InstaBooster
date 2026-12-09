from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🎬 Promote Reel – ₹5 each",
                callback_data="buy_reel",
            )
        ],
        [
            InlineKeyboardButton(
                "👤 Promote Profile – ₹49",
                callback_data="buy_profile",
            )
        ],
        [
            InlineKeyboardButton(
                "⭐ Featured Profiles",
                callback_data="featured",
            )
        ],
        [
            InlineKeyboardButton(
                "📦 My Orders",
                callback_data="my_orders",
            )
        ],
        [
            InlineKeyboardButton(
                "☎️ Contact Admin",
                callback_data="contact",
            )
        ],
    ])


def admin_order_buttons(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ Verify Payment",
                callback_data=f"payok:{order_id}",
            ),
            InlineKeyboardButton(
                "❌ Reject Payment",
                callback_data=f"payno:{order_id}",
            ),
        ],
        [
            InlineKeyboardButton(
                "🚀 Approve Promotion",
                callback_data=f"approve:{order_id}",
            ),
            InlineKeyboardButton(
                "⛔ Reject Order",
                callback_data=f"reject:{order_id}",
            ),
        ],
        [
            InlineKeyboardButton(
                "⭐ Toggle Featured",
                callback_data=f"feature:{order_id}",
            )
        ],
    ])
