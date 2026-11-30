"""Telegram command, message, and callback handlers for BurgerByte."""

from __future__ import annotations

from sqlalchemy.orm import sessionmaker
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from burgerbyte.config import get_support_username
from burgerbyte.database import (
    PROMO_RULES,
    add_to_cart,
    apply_promo_code,
    calculate_cart_summary,
    checkout_cart,
    clear_cart,
    format_price,
    get_default_session_factory,
    get_user_orders,
    remove_from_cart,
)
from burgerbyte.views import (
    MAIN_MENU_KEYBOARD,
    build_cart_view,
    build_menu_view,
    format_order_receipt,
)


def _get_session_factory(context: ContextTypes.DEFAULT_TYPE) -> sessionmaker:
    """Resolve the database sessionmaker from bot_data or fall back to default."""
    factory = context.bot_data.get("session_factory") if context and context.bot_data else None
    return factory or get_default_session_factory()


async def _safe_edit_message(query, text: str, reply_markup: InlineKeyboardMarkup | None = None):
    """Edit callback message safely, ignoring no-op edits."""
    try:
        await query.edit_message_text(text=text, reply_markup=reply_markup)
    except BadRequest as exc:
        if "Message is not modified" not in str(exc):
            raise


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    with _get_session_factory(context)() as db:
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
    with _get_session_factory(context)() as db:
        text, markup = build_menu_view(db, "single", update.effective_user.id)
    await update.message.reply_text(text, reply_markup=markup)


async def handle_combos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with _get_session_factory(context)() as db:
        text, markup = build_menu_view(db, "combo", update.effective_user.id)
    await update.message.reply_text(text, reply_markup=markup)


async def show_cart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with _get_session_factory(context)() as db:
        text, markup = build_cart_view(db, update.effective_user.id)
    await update.message.reply_text(text, reply_markup=markup)


async def show_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    with _get_session_factory(context)() as db:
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
    with _get_session_factory(context)() as db:
        ok, message = apply_promo_code(db, user_id, code)
        text, markup = build_cart_view(db, user_id)

    prefix = "✅" if ok else "⚠️"
    await update.message.reply_text(f"{prefix} {message}\n\n{text}", reply_markup=markup)


async def clear_cart_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    with _get_session_factory(context)() as db:
        clear_cart(db, user_id)
    await update.message.reply_text("Your cart has been cleared! 🗑️")


async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Start a chat with our support team here: {get_support_username()}"
    )


async def handle_hours(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("We are open 24/7! Get your midnight snack now.")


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
    factory = _get_session_factory(context)

    if data.startswith("add:"):
        item_key = data.split(":", 1)[1]
        with factory() as db:
            added_item = add_to_cart(db, user_id, item_key, delta=1)
            if added_item is None:
                await query.answer("Item is currently unavailable.", show_alert=True)
                return
            note = (
                f"✅ Added {added_item.emoji} {added_item.name} "
                f"({format_price(added_item.price_cents)}) to your cart!"
            )
            text, markup = build_menu_view(db, added_item.category, user_id, status_note=note)
        await query.answer(f"Added {added_item.name} to cart!")
        await _safe_edit_message(query, text, markup)
        return

    if data == "nav:menu":
        await query.answer()
        with factory() as db:
            text, markup = build_menu_view(db, "single", user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data == "nav:combos":
        await query.answer()
        with factory() as db:
            text, markup = build_menu_view(db, "combo", user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data == "nav:cart":
        await query.answer()
        with factory() as db:
            text, markup = build_cart_view(db, user_id)
        await _safe_edit_message(query, text, markup)
        return

    if data.startswith("cart_inc:"):
        item_key = data.split(":", 1)[1]
        with factory() as db:
            add_to_cart(db, user_id, item_key, delta=1)
            text, markup = build_cart_view(db, user_id)
        await query.answer("Quantity updated")
        await _safe_edit_message(query, text, markup)
        return

    if data.startswith("cart_dec:"):
        item_key = data.split(":", 1)[1]
        with factory() as db:
            add_to_cart(db, user_id, item_key, delta=-1)
            text, markup = build_cart_view(db, user_id)
        await query.answer("Quantity updated")
        await _safe_edit_message(query, text, markup)
        return

    if data.startswith("cart_del:"):
        item_key = data.split(":", 1)[1]
        with factory() as db:
            remove_from_cart(db, user_id, item_key)
            text, markup = build_cart_view(db, user_id)
        await query.answer("Item removed")
        await _safe_edit_message(query, text, markup)
        return

    if data.startswith("promo_apply:"):
        code = data.split(":", 1)[1]
        with factory() as db:
            ok, msg = apply_promo_code(db, user_id, code)
            text, markup = build_cart_view(db, user_id)
        await query.answer(msg, show_alert=not ok)
        await _safe_edit_message(query, text, markup)
        return

    if data == "promo_remove":
        with factory() as db:
            _, msg = apply_promo_code(db, user_id, "CLEAR")
            text, markup = build_cart_view(db, user_id)
        await query.answer(msg)
        await _safe_edit_message(query, text, markup)
        return

    if data == "clear_cart":
        with factory() as db:
            clear_cart(db, user_id)
            text, markup = build_cart_view(db, user_id)
        await query.answer("Cart cleared")
        await _safe_edit_message(query, f"Your cart has been cleared! 🗑️\n\n{text}", markup)
        return

    if data == "checkout_prompt":
        with factory() as db:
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
        with factory() as db:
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
