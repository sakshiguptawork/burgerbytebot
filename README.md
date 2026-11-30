# BurgerByte Bot

A structured Python Telegram ordering bot project for **BurgerByte**, built with `python-telegram-bot` and `SQLAlchemy` (SQLite).

## Features

- **Singles & Value Combos Menu**: Browse individual items (Burgers, Cheeseburgers, Fries, Drinks) and discounted Combo meals (Classic Combo, Cheeseburger Combo, Duo Feast Combo, Snack Combo).
- **Live Cart & Total Calculation**: View itemized unit prices, line totals, combo savings, promo discounts, and final total amount.
- **Interactive Cart Controls**: Increment (`+`), decrement (`-`), remove items, or clear the cart directly via inline buttons.
- **Promo Codes**: Apply discount codes (`BURGER10` for 10% off, `BYTE5` for $5.00 off orders of $20.00+).
- **SQLite Database Persistence**: Stores menu items, active carts, applied promo codes, and confirmed orders (`menu_items`, `cart_items`, `user_cart_meta`, `orders`, `order_items`) in `shop.db` with automatic schema migration.
- **Checkout & Order History**: Confirm orders to generate itemized receipts (`#BB-XXXX`) and view recent orders with `/orders` or the **Orders** button.
- **CI & Project Templates**: Automated GitHub Actions unit testing and issue/PR templates ready for GitHub Projects tracking.

## Project Structure

```text
burger-byte-bot/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.yml
│   │   └── feature_request.yml
│   ├── workflows/
│   │   └── ci.yml
│   └── PULL_REQUEST_TEMPLATE.md
├── src/burgerbyte/
│   ├── __init__.py
│   ├── bot.py          # Application factory and polling entry point
│   ├── config.py       # .env loader and runtime configuration
│   ├── database.py     # SQLAlchemy models, migrations, seeding, totals & orders
│   ├── handlers.py     # Telegram command, message, and callback handlers
│   └── views.py        # Menu, combos, cart, and order receipt formatters
├── tests/
│   ├── __init__.py
│   ├── test_database.py
│   └── test_views_and_config.py
├── .env.example
├── .gitignore
├── CONTRIBUTING.md
├── LICENSE
├── main.py             # Convenience root entry point
├── pyproject.toml
├── requirements.txt
└── ROADMAP.md
```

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
   *(Optional editable install with CLI command `burgerbyte`: `pip install -e .`)*

3. **Configure environment variables**
   Copy `.env.example` to `.env` and add your BotFather token:
   ```env
   BOT_TOKEN=your_telegram_bot_token_here
   SUPPORT_USERNAME=@support_user
   ```

4. **Run tests**
   ```bash
   python -m unittest discover -s tests -v
   ```

5. **Start the bot**
   ```bash
   python main.py
   ```
