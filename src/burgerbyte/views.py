"""Telegram message text and inline keyboard builders."""

from __future__ import annotations

from sqlalchemy.orm import Session
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton

from burgerbyte.database import (
    Order,
    calculate_cart_summary,
    format_price,
    get_menu_items,
)

MAIN_MENU_KEYBOARD = [
    [KeyboardButton("Menu"), KeyboardButton("Combos")],
    [KeyboardButton("Cart"), KeyboardButton("Orders")],
    [KeyboardButton("Contact"), KeyboardButton("Hours")],
]


def build_menu_view(
    db: Session, category: str, user_id: int, status_note: str | None = None
) -> tuple[str, InlineKeyboardMarkup]:
    """Build text and inline buttons for either single items or combo meals."""
    items = get_menu_items(db, category=category)
    summary = calculate_cart_summary(db, user_id)

    lines = (
        ["🎁 BurgerByte Value Combos", ""]
        if category == "combo"
        else ["🍔 BurgerByte Menu", ""]
    )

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


def build_cart_view(db: Session, user_id: int) -> tuple[str, InlineKeyboardMarkup]:
    """Build the formatted cart breakdown, totals, and interactive controls."""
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


def format_order_receipt(order: Order) -> str:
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
