from __future__ import annotations

import os
from pathlib import Path

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.error import BadRequest
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from database import (
    PROMO_RULES,
    add_to_cart,
    apply_promo_code,
    calculate_cart_summary,
    checkout_cart,
    clear_cart,
    format_price,
    get_menu_items,
    get_user_orders,
    remove_from_cart,
    session_local,
)

MAIN_MENU_KEYBOARD = [
    [KeyboardButton("Menu"), KeyboardButton("Combos")],
    [KeyboardButton("Cart"), KeyboardButton("Orders")],
    [KeyboardButton("Contact"), KeyboardButton("Hours")],
]


def load_env_file(env_path: str | Path = ".env") -> None:
    """Load key=value pairs from a local .env file if present."""
    path = Path(env_path)
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def get_bot_token() -> str:
    """Retrieve the Telegram bot token from environment variables."""
    load_env_file()
    token = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError(
            "BOT_TOKEN is not set. Add BOT_TOKEN=<your_token> to a local .env file or environment."
        )
    return token


def build_menu_view(
    category: str, user_id: int, status_note: str | None = None
) -> tuple[str, InlineKeyboardMarkup]:
    """Build text and inline buttons for either single items or combo meals."""
    with session_local() as db:
        items = get_menu_items(db, category=category)
        summary = calculate_cart_summary(db, user_id)

    if category == "combo":
        lines = ["🎁 BurgerByte Value Combos", ""]
    else:
        lines = ["🍔 BurgerByte Menu", ""]

    keyboard: list[list[InlineKeyboardButton]] = []
    for item in items:
        price_str = format_price(item.price_cents)
        if item.savings_cents > 0:
            savings_str = format_price(item.savings_cents)
            lines.append(
                f"{item.emoji} {item.name} — {price_str} (Save {savings_str})\n"
                f"   {item.description}"
            )
        else:
            lines.append(f"{item.emoji} {item.name} — {price_str}\n   {item.description}")

        keyboard.append(
            [
                InlineKeyboardButton(
                    f"➕ {item.emoji} {item.name} ({price_str})",
                    callback_data=f"add:{item.key}",
                )
            ]
        )

    switch_btn = (
        InlineKeyboardButton("🍔 Singles Menu", callback_data="nav:menu")
        if category == "combo"
        else InlineKeyboardButton("🎁 Value Combos", callback_data="nav:combos")
    )
    cart_label = (
        f"🛒 Cart ({summary['total_quantity']} • {format_price(summary['total_cents'])})"
        if summary["total_quantity"] > 0
        else "🛒 View Cart"
    )
    keyboard.append([switch_btn, InlineKeyboardButton(cart_label, callback_data="nav:cart")])

    if status_note:
        lines.extend(["", status_note])

    return "\n".join(lines), InlineKeyboardMarkup(keyboard)


def build_cart_view(user_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    """Build the formatted cart breakdown, totals, and interactive controls."""
    with session_local() as db:
        summary = calculate_cart_summary(db, user_id)

    if not summary["items"]:
        keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("🍔 Browse Menu", callback_data="nav:menu"),
                    InlineKeyboardButton("🎁 Value Combos", callback_data="nav:combos"),
                ]
            ]
        )
        return "Your cart is empty! 🛒\nTap below to explore our menu or combos.", keyboard

    lines = ["🛒 Your Cart", ""]
    keyboard: list[list[InlineKeyboardButton]] = []

    for item in summary["items"]:
        unit_str = format_price(item["unit_price_cents"])
        line_str = format_price(item["line_total_cents"])
        lines.append(
            f"{item['emoji']} {item['item_name']} × {item['quantity']} "
            f"({unit_str} each) = {line_str}"
        )
        key = item["item_key"]
        keyboard.append(
            [
                InlineKeyboardButton(f"➖ {item['item_name']}", callback_data=f"cart_dec:{key}"),
                InlineKeyboardButton("➕", callback_data=f"cart_inc:{key}"),
                InlineKeyboardButton("🗑️", callback_data=f"cart_del:{key}"),
            ]
        )

    lines.append("")
    lines.append(f"Subtotal: {format_price(summary['subtotal_cents'])}")

    if summary["combo_savings_cents"] > 0:
        lines.append(f"Combo Savings: {format_price(summary['combo_savings_cents'])} 🎉")

    if summary["promo_code"] and summary["discount_cents"] > 0:
        lines.append(
            f"Promo ({summary['promo_code']}): -{format_price(summary['discount_cents'])}"
        )

    total_str = format_price(summary["total_cents"])
    lines.append(f"Total Amount: {total_str}")

    promo_row = (
        [InlineKeyboardButton("🎟️ Remove Promo", callback_data="promo_remove")]
        if summary["promo_code"]
        else [InlineKeyboardButton("🎟️ Apply BURGER10 (10% Off)", callback_data="promo_apply:BURGER10")]
    )
    keyboard.append(promo_row)
    keyboard.append(
        [
            InlineKeyboardButton("🗑️ Clear Cart", callback_data="clear_cart"),
            InlineKeyboardButton(f"✅ Checkout ({total_str})", callback_data="checkout_prompt"),
        ]
    )
    keyboard.append(
        [
            InlineKeyboardButton("🍔 Add Items", callback_data="nav:menu"),
            InlineKeyboardButton("🎁 Add Combos", callback_data="nav:combos"),
        ]
    )

    return "\n".join(lines), InlineKeyboardMarkup(keyboard)


def format_order_receipt(order) -> str:
    """Format a confirmed database Order into a readable receipt."""
    lines = [
        f"🧾 Order #BB-{order.id:04d} ({order.status})",
        f"Date: {order.created_at.strftime('%Y-%m-%d %H:%M UTC')}",
        "",
    ]
    for item in order.items:
        lines.append(
            f"• {item.item_name} × {item.quantity} — {format_price(item.line_total_cents)}"
        )
    lines.append("")
    lines.append(f"Subtotal: {format_price(order.subtotal_cents)}")
    if order.discount_cents > 0:
        promo_label = f" ({order.promo_code})" if order.promo_code else ""
        lines.append(f"Discount{promo_label}: -{format_price(order.discount_cents)}")
    lines.append(f"Total Paid: {format_price(order.total_cents)}")
    return "\n".join(lines)


async def _safe_edit_message(query, text: str, reply_markup: InlineKeyboardMarkup | None = None):
    """Edit callback message safely, ignoring no-op edits."""
    try:
        await query.edit_message_text(text=text, reply_markup=reply_markup)
    except BadRequest as exc:
        if "Message is not modified" not in str(exc):
            raise


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    with session_local() as db:
        summary = calculate_cart_summary(db, user_id)

    reply_markup = ReplyKeyboardMarkup(
        MAIN_MENU_KEYBOARD,
        resize_keyboard=True,
        one_time_keyboard=False,
    )

    welcome = (
        "Welcome to BurgerByte 🍔!\n"
        "Browse single items or save with our Value Combos.\n"
        "Tip: Use /promo BURGER10 for 10% off or /promo BYTE5 for $5 off $20+."
    )
    if summary["total_quantity"] > 0:
        welcome += (
            f"\n\nYou currently have {summary['total_quantity']} item(s) in your cart "
            f"({format_price(summary['total_cents'])})."
        )

    await update.message.reply_text(welcome, reply_markup=reply_markup)


async def handle_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text, markup = build_menu_view("single", update.effective_user.id)
    await update.message.reply_text(text, reply_markup=markup)


async def handle_combos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text, markup = build_menu_view("combo", update.effective_user.id)
    await update.message.reply_text(text, reply_markup=markup)


async def show_cart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text, markup = build_cart_view(update.effective_user.id)
    await update.message.reply_text(text, reply_markup=markup)


async def show_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    with session_local() as db:
        orders = get_user_orders(db, user_id, limit=5)

    if not orders:
        await update.message.reply_text(
            "You haven't placed any orders yet. Tap Menu or Combos to start!"
        )
        return

    sections = ["📦 Your Recent Orders", ""]
    for order in orders:
        sections.append(format_order_receipt(order))
        sections.append("— — — — —")
    await update.message.reply_text("\n".join(sections[:-1]))


async def promo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not context.args:
        rules_text = "\n".join(
            f"• {code}: {rule['description']}" for code, rule in PROMO_RULES.items()
        )
        await update.message.reply_text(
            f"Usage: /promo <CODE> (or /promo clear)\n\nAvailable codes:\n{rules_text}"
        )
        return

    code = context.args[0]
    with session_local() as db:
        ok, message = apply_promo_code(db, user_id, code)

    prefix = "✅" if ok else "⚠️"
    text, markup = build_cart_view(user_id)
    await update.message.reply_text(f"{prefix} {message}\n\n{text}", reply_markup=markup)


async def clear_cart_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    with session_local() as db:
        clear_cart(db, user_id)
    await update.message.reply_text("Your cart has been cleared! 🗑️")


async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    support_handle = os.getenv("SUPPORT_USERNAME", "@support_user")
    await update.message.reply_text(
        f"Start a chat with our support team here: {support_handle}"
    )


async def handle_hours(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "We are open 24/7! Get your midnight snack now."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🍔 BurgerByte Commands:\n"
        "/start — Main menu\n"
        "/menu — Browse burgers, fries & drinks\n"
        "/combos — Browse value combos\n"
        "/showcart — View cart & total amount\n"
        "/promo <CODE> — Apply promo (BURGER10, BYTE5)\n"
        "/orders — View order history\n"
        "/clear — Clear your cart"
    )


async def handle_fallback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Use the Menu, Combos, Cart, or Orders buttons below (or /help for commands)."
    )


async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data or ""
    user = update.effective_user
    user_id = user.id

    if data.startswith("add:"):
        item_key = data.split(":", 1)[1]
        with session_local() as db:
            added_item = add_to_cart(db, user_id, item_key, delta=1)
        if added_item is None:
            await query.answer("Item is currently unavailable.", show_alert=True)
            return
        await query.answer(f"Added {added_item.name} to cart!")
        category = added_item.category
        note = f"✅ Added {added_item.emoji} {added_item.name} ({format_price(added_item.price_cents)}) to your cart!"
        text, markup = build_menu_view(category, user_id, status_note=note)
        await _safe_edit_message(query, text, markup)
        return

    if data == "nav:menu":
        await query.answer()
        text, markup = build_menu_view("single", user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data == "nav:combos":
        await query.answer()
        text, markup = build_menu_view("combo", user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data == "nav:cart":
        await query.answer()
        text, markup = build_cart_view(user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data.startswith("cart_inc:"):
        item_key = data.split(":", 1)[1]
        with session_local() as db:
            add_to_cart(db, user_id, item_key, delta=1)
        await query.answer("Quantity updated")
        text, markup = build_cart_view(user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data.startswith("cart_dec:"):
        item_key = data.split(":", 1)[1]
        with session_local() as db:
            add_to_cart(db, user_id, item_key, delta=-1)
        await query.answer("Quantity updated")
        text, markup = build_cart_view(user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data.startswith("cart_del:"):
        item_key = data.split(":", 1)[1]
        with session_local() as db:
            remove_from_cart(db, user_id, item_key)
        await query.answer("Item removed")
        text, markup = build_cart_view(user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data.startswith("promo_apply:"):
        code = data.split(":", 1)[1]
        with session_local() as db:
            ok, msg = apply_promo_code(db, user_id, code)
        await query.answer(msg, show_alert=not ok)
        text, markup = build_cart_view(user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data == "promo_remove":
        with session_local() as db:
            _, msg = apply_promo_code(db, user_id, "CLEAR")
        await query.answer(msg)
        text, markup = build_cart_view(user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data == "clear_cart":
        with session_local() as db:
            clear_cart(db, user_id)
        await query.answer("Cart cleared")
        text, markup = build_cart_view(user_id)
        await _safe_edit_message(query, f"Your cart has been cleared! 🗑️\n\n{text}", markup)
        return

    if data == "checkout_prompt":
        with session_local() as db:
            summary = calculate_cart_summary(db, user_id)
        if not summary["items"]:
            await query.answer("Your cart is empty!", show_alert=True)
            return
        await query.answer()
        total_str = format_price(summary["total_cents"])
        confirm_markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        f"✅ Confirm Order ({total_str})", callback_data="checkout_confirm"
                    ),
                    InlineKeyboardButton("⬅️ Back to Cart", callback_data="nav:cart"),
                ]
            ]
        )
        await _safe_edit_message(
            query,
            f"Ready to place your order for {summary['total_quantity']} item(s)?\n"
            f"Total Amount: {total_str}",
            confirm_markup,
        )
        return

    if data == "checkout_confirm":
        customer_name = user.full_name or user.username or str(user_id)
        with session_local() as db:
            order = checkout_cart(db, user_id, customer_name=customer_name)
        if order is None:
            await query.answer("Your cart is empty!", show_alert=True)
            return
        await query.answer("Order confirmed!")
        receipt = format_order_receipt(order)
        after_markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("🍔 Order Again", callback_data="nav:menu"),
                    InlineKeyboardButton("🎁 Combos", callback_data="nav:combos"),
                ]
            ]
        )
        await _safe_edit_message(
            query,
            f"🎉 Thank you for your order!\n\n{receipt}",
            after_markup,
        )
        return

    await query.answer()


def build_application():
    """Construct and configure the Telegram Bot Application."""
    token = get_bot_token()
    app = ApplicationBuilder().token(token).build()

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


if __name__ == "__main__":
    print("Bot is running...")
    application = build_application()
    application.run_polling()
