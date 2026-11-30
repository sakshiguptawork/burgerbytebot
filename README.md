# BurgerByte Telegram Bot

A Telegram ordering bot for **BurgerByte** built with `python-telegram-bot` and `SQLAlchemy` (SQLite).

## Features

- **Singles & Value Combos Menu**: Browse individual items (Burgers, Cheeseburgers, Fries, Drinks) and discounted Combo meals (Classic Combo, Cheeseburger Combo, Duo Feast Combo, Snack Combo).
- **Live Cart & Total Calculation**: View itemized unit prices, line totals, combo savings, promo discounts, and final total amount.
- **Interactive Cart Controls**: Increment (`+`), decrement (`-`), remove items, or clear the cart directly via inline buttons.
- **Promo Codes**: Apply discount codes (`BURGER10` for 10% off, `BYTE5` for $5.00 off orders of $20.00+).
- **SQLite Database Persistence**: Stores menu items, active carts, applied promo codes, and confirmed orders (`menu_items`, `cart_items`, `user_cart_meta`, `orders`, `order_items`) in `shop.db` with automatic schema migration.
- **Checkout & Order History**: Confirm orders to generate itemized receipts (`#BB-XXXX`) and view recent orders with `/orders` or the **Orders** button.

## Project Structure

- `main.py` — Telegram bot handlers, interactive keyboards, and view formatters
- `database.py` — SQLAlchemy models, schema migration, menu seeding, cart totals, and order checkout logic
- `test_bot.py` — Unit tests for database operations, migrations, totals, promos, and view builders
- `.env.example` — Sample environment variables template
- `requirements.txt` — Python dependencies

## Setup & Running Locally

1. **Create and activate a virtual environment**
   ```bash
   python -m venv venv
   # Windows PowerShell:
   .\venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   Copy `.env.example` to `.env` and add your BotFather token:
   ```env
   BOT_TOKEN=your_telegram_bot_token_here
   SUPPORT_USERNAME=@support_user
   ```

4. **Run tests**
   ```bash
   python -m unittest -v test_bot.py
   ```

5. **Start the bot**
   ```bash
   python main.py
   ```
