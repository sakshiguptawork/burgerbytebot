"""Database models, migrations, menu seeding, cart totals, and orders."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    create_engine,
    inspect,
    text,
)
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker

from burgerbyte.config import get_database_url

Base = declarative_base()

DEFAULT_MENU_ITEMS: list[dict[str, Any]] = [
    {
        "key": "burger",
        "name": "Burger",
        "emoji": "🍔",
        "category": "single",
        "description": "Juicy grilled beef burger with fresh toppings",
        "price_cents": 1000,
        "savings_cents": 0,
    },
    {
        "key": "cheeseburger",
        "name": "Cheeseburger",
        "emoji": "🧀",
        "category": "single",
        "description": "Classic burger topped with melted cheddar",
        "price_cents": 1200,
        "savings_cents": 0,
    },
    {
        "key": "fries",
        "name": "Fries",
        "emoji": "🍟",
        "category": "single",
        "description": "Crispy golden seasoned fries",
        "price_cents": 500,
        "savings_cents": 0,
    },
    {
        "key": "drinks",
        "name": "Drink",
        "emoji": "🥤",
        "category": "single",
        "description": "Chilled soft drink (350ml)",
        "price_cents": 300,
        "savings_cents": 0,
    },
    {
        "key": "combo_classic",
        "name": "Classic Combo",
        "emoji": "🍔",
        "category": "combo",
        "description": "Burger + Fries + Drink",
        "price_cents": 1500,
        "savings_cents": 300,
    },
    {
        "key": "combo_cheese",
        "name": "Cheeseburger Combo",
        "emoji": "🧀",
        "category": "combo",
        "description": "Cheeseburger + Fries + Drink",
        "price_cents": 1700,
        "savings_cents": 300,
    },
    {
        "key": "combo_duo",
        "name": "Duo Feast Combo",
        "emoji": "🎉",
        "category": "combo",
        "description": "2 Burgers + 2 Fries + 2 Drinks",
        "price_cents": 2800,
        "savings_cents": 800,
    },
    {
        "key": "combo_snack",
        "name": "Snack Combo",
        "emoji": "🍟",
        "category": "combo",
        "description": "Fries + Drink",
        "price_cents": 700,
        "savings_cents": 100,
    },
]

LEGACY_PRICES_CENTS = {
    "burger": 1000,
    "fries": 500,
    "drinks": 300,
}

PROMO_RULES: dict[str, dict[str, Any]] = {
    "BURGER10": {
        "type": "percent",
        "value": 10,
        "min_subtotal_cents": 0,
        "description": "10% off your entire order",
    },
    "BYTE5": {
        "type": "fixed",
        "value": 500,
        "min_subtotal_cents": 2000,
        "description": "$5.00 off orders of $20.00 or more",
    },
}

_default_session_factory: sessionmaker | None = None


class MenuItem(Base):
    """Represents a single menu item or combo meal stored in the database."""

    __tablename__ = "menu_items"

    id = Column(Integer, primary_key=True)
    key = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)
    emoji = Column(String, default="")
    category = Column(String, nullable=False, default="single")
    description = Column(String, default="")
    price_cents = Column(Integer, nullable=False)
    savings_cents = Column(Integer, nullable=False, default=0)
    is_available = Column(Boolean, nullable=False, default=True)


class CartItem(Base):
    """Represents an item currently in a user's shopping cart."""

    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    item_key = Column(String, nullable=False, default="")
    item_name = Column(String, nullable=False)
    unit_price_cents = Column(Integer, nullable=False, default=0)
    quantity = Column(Integer, nullable=False, default=1)


class UserCartMeta(Base):
    """Stores per-user cart metadata such as an active promo code."""

    __tablename__ = "user_cart_meta"

    user_id = Column(Integer, primary_key=True)
    promo_code = Column(String, nullable=True)


class Order(Base):
    """Represents a completed order placed by a Telegram user."""

    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    customer_name = Column(String, nullable=False, default="")
    subtotal_cents = Column(Integer, nullable=False)
    discount_cents = Column(Integer, nullable=False, default=0)
    total_cents = Column(Integer, nullable=False)
    promo_code = Column(String, nullable=True)
    status = Column(String, nullable=False, default="Confirmed")
    created_at = Column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    items = relationship(
        "OrderItem", back_populates="order", cascade="all, delete-orphan"
    )


class OrderItem(Base):
    """Represents a line item belonging to a completed order."""

    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    item_key = Column(String, nullable=False)
    item_name = Column(String, nullable=False)
    unit_price_cents = Column(Integer, nullable=False)
    quantity = Column(Integer, nullable=False)
    line_total_cents = Column(Integer, nullable=False)

    order = relationship("Order", back_populates="items")


def format_price(cents: int) -> str:
    """Format an integer cent amount as a USD price string."""
    return f"${cents / 100:.2f}"


def _migrate_legacy_cart_table(db_engine) -> None:
    """Add new columns to an existing cart_items table without losing rows."""
    inspector = inspect(db_engine)
    if "cart_items" not in inspector.get_table_names():
        return

    existing_cols = {col["name"] for col in inspector.get_columns("cart_items")}
    with db_engine.begin() as conn:
        if "item_key" not in existing_cols:
            conn.execute(
                text("ALTER TABLE cart_items ADD COLUMN item_key VARCHAR NOT NULL DEFAULT ''")
            )
            conn.execute(
                text("UPDATE cart_items SET item_key = LOWER(item_name) WHERE item_key = ''")
            )
        if "unit_price_cents" not in existing_cols:
            conn.execute(
                text(
                    "ALTER TABLE cart_items ADD COLUMN unit_price_cents INTEGER NOT NULL DEFAULT 0"
                )
            )
            for legacy_key, price in LEGACY_PRICES_CENTS.items():
                conn.execute(
                    text(
                        "UPDATE cart_items SET unit_price_cents = :price "
                        "WHERE LOWER(item_key) = :key AND unit_price_cents = 0"
                    ),
                    {"price": price, "key": legacy_key},
                )


def seed_menu_items(db: Session) -> None:
    """Insert default menu items and combos if they do not yet exist."""
    existing_keys = {row[0] for row in db.query(MenuItem.key).all()}
    added = False
    for item_data in DEFAULT_MENU_ITEMS:
        if item_data["key"] not in existing_keys:
            db.add(MenuItem(**item_data))
            added = True
    if added:
        db.commit()


def init_db(database_url: str | None = None):
    """Initialize database tables, run migrations, seed menu, and return sessionmaker."""
    url = database_url or get_database_url()
    db_engine = create_engine(url)
    Base.metadata.create_all(db_engine)
    _migrate_legacy_cart_table(db_engine)
    factory = sessionmaker(bind=db_engine, expire_on_commit=False)
    with factory() as db:
        seed_menu_items(db)
    return db_engine, factory


def get_default_session_factory() -> sessionmaker:
    """Lazily initialize and return the default application sessionmaker."""
    global _default_session_factory
    if _default_session_factory is None:
        _, _default_session_factory = init_db()
    return _default_session_factory


def get_menu_items(db: Session, category: str | None = None) -> list[MenuItem]:
    """Fetch available menu items, optionally filtered by category."""
    query = db.query(MenuItem).filter(MenuItem.is_available.is_(True))
    if category is not None:
        query = query.filter(MenuItem.category == category)
    return query.order_by(MenuItem.id.asc()).all()


def get_menu_item(db: Session, item_key: str) -> MenuItem | None:
    """Look up a single available menu item by its unique key."""
    return (
        db.query(MenuItem)
        .filter(MenuItem.key == item_key, MenuItem.is_available.is_(True))
        .first()
    )


def add_to_cart(db: Session, user_id: int, item_key: str, delta: int = 1) -> MenuItem | None:
    """Adjust the quantity of an item in the user's cart; removes if quantity <= 0."""
    menu_item = get_menu_item(db, item_key)
    existing = (
        db.query(CartItem)
        .filter(CartItem.user_id == user_id, CartItem.item_key == item_key)
        .first()
    )

    if existing is None:
        if menu_item is None or delta <= 0:
            return None
        db.add(
            CartItem(
                user_id=user_id,
                item_key=menu_item.key,
                item_name=menu_item.name,
                unit_price_cents=menu_item.price_cents,
                quantity=delta,
            )
        )
        db.commit()
        return menu_item

    new_qty = existing.quantity + delta
    if new_qty <= 0:
        db.delete(existing)
    else:
        existing.quantity = new_qty
        if menu_item is not None:
            existing.unit_price_cents = menu_item.price_cents
            existing.item_name = menu_item.name
    db.commit()
    return menu_item


def remove_from_cart(db: Session, user_id: int, item_key: str) -> bool:
    """Remove a specific item completely from the user's cart."""
    deleted = (
        db.query(CartItem)
        .filter(CartItem.user_id == user_id, CartItem.item_key == item_key)
        .delete()
    )
    db.commit()
    return deleted > 0


def clear_cart(db: Session, user_id: int) -> None:
    """Remove all cart items and any applied promo code for the user."""
    db.query(CartItem).filter(CartItem.user_id == user_id).delete()
    db.query(UserCartMeta).filter(UserCartMeta.user_id == user_id).delete()
    db.commit()


def _compute_promo_discount(promo_code: str | None, subtotal_cents: int) -> int:
    """Calculate promo discount in cents for a given subtotal."""
    if not promo_code:
        return 0
    rule = PROMO_RULES.get(promo_code.upper())
    if not rule or subtotal_cents < rule["min_subtotal_cents"]:
        return 0
    if rule["type"] == "percent":
        return (subtotal_cents * rule["value"]) // 100
    return min(rule["value"], subtotal_cents)


def apply_promo_code(db: Session, user_id: int, code: str) -> tuple[bool, str]:
    """Validate and save a promo code for the user's current cart."""
    normalized = code.strip().upper()
    if normalized in ("NONE", "CLEAR", "REMOVE"):
        db.query(UserCartMeta).filter(UserCartMeta.user_id == user_id).delete()
        db.commit()
        return True, "Promo code removed."

    rule = PROMO_RULES.get(normalized)
    if not rule:
        valid_codes = ", ".join(PROMO_RULES.keys())
        return False, f"Invalid promo code `{normalized}`. Try: {valid_codes}"

    summary = calculate_cart_summary(db, user_id)
    if summary["subtotal_cents"] < rule["min_subtotal_cents"]:
        min_req = format_price(rule["min_subtotal_cents"])
        return False, f"Promo `{normalized}` requires a minimum subtotal of {min_req}."

    meta = db.query(UserCartMeta).filter(UserCartMeta.user_id == user_id).first()
    if meta is None:
        db.add(UserCartMeta(user_id=user_id, promo_code=normalized))
    else:
        meta.promo_code = normalized
    db.commit()
    return True, f"Promo code `{normalized}` applied ({rule['description']})!"


def calculate_cart_summary(db: Session, user_id: int) -> dict[str, Any]:
    """Compute itemized line totals, combo savings, discounts, and final total."""
    cart_rows = (
        db.query(CartItem)
        .filter(CartItem.user_id == user_id)
        .order_by(CartItem.id.asc())
        .all()
    )
    menu_lookup = {m.key: m for m in db.query(MenuItem).all()}
    meta = db.query(UserCartMeta).filter(UserCartMeta.user_id == user_id).first()

    items: list[dict[str, Any]] = []
    subtotal_cents = 0
    combo_savings_cents = 0
    total_quantity = 0

    for row in cart_rows:
        key = row.item_key or row.item_name.lower()
        menu_item = menu_lookup.get(key)
        unit_price = (
            menu_item.price_cents
            if menu_item is not None
            else (row.unit_price_cents or LEGACY_PRICES_CENTS.get(key, 0))
        )
        line_total = unit_price * row.quantity
        item_savings = (menu_item.savings_cents if menu_item else 0) * row.quantity

        subtotal_cents += line_total
        combo_savings_cents += item_savings
        total_quantity += row.quantity

        items.append(
            {
                "item_key": key,
                "item_name": menu_item.name if menu_item else row.item_name.capitalize(),
                "emoji": menu_item.emoji if menu_item else "🍽️",
                "unit_price_cents": unit_price,
                "quantity": row.quantity,
                "line_total_cents": line_total,
            }
        )

    promo_code = meta.promo_code if meta else None
    discount_cents = _compute_promo_discount(promo_code, subtotal_cents)
    if promo_code and discount_cents == 0 and subtotal_cents > 0:
        promo_code = None

    total_cents = max(0, subtotal_cents - discount_cents)

    return {
        "items": items,
        "total_quantity": total_quantity,
        "subtotal_cents": subtotal_cents,
        "combo_savings_cents": combo_savings_cents,
        "promo_code": promo_code,
        "discount_cents": discount_cents,
        "total_cents": total_cents,
    }


def checkout_cart(
    db: Session, user_id: int, customer_name: str = ""
) -> Order | None:
    """Persist the current cart as a confirmed Order and clear the cart."""
    summary = calculate_cart_summary(db, user_id)
    if not summary["items"]:
        return None

    order = Order(
        user_id=user_id,
        customer_name=customer_name,
        subtotal_cents=summary["subtotal_cents"],
        discount_cents=summary["discount_cents"],
        total_cents=summary["total_cents"],
        promo_code=summary["promo_code"],
        status="Confirmed",
    )
    for item in summary["items"]:
        order.items.append(
            OrderItem(
                item_key=item["item_key"],
                item_name=item["item_name"],
                unit_price_cents=item["unit_price_cents"],
                quantity=item["quantity"],
                line_total_cents=item["line_total_cents"],
            )
        )

    db.add(order)
    db.query(CartItem).filter(CartItem.user_id == user_id).delete()
    db.query(UserCartMeta).filter(UserCartMeta.user_id == user_id).delete()
    db.commit()
    db.refresh(order)
    _ = list(order.items)
    return order


def get_user_orders(db: Session, user_id: int, limit: int = 5) -> list[Order]:
    """Return the most recent orders placed by a user."""
    orders = (
        db.query(Order)
        .filter(Order.user_id == user_id)
        .order_by(Order.id.desc())
        .limit(limit)
        .all()
    )
    for order in orders:
        _ = list(order.items)
    return orders
