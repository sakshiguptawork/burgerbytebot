# BurgerByte Roadmap

Use this roadmap alongside your **GitHub Projects** board (`Backlog` → `In Progress` → `Done`) to track upcoming features.

## Done
- [x] Singles & Value Combos menu (`src/burgerbyte/views.py`, `src/burgerbyte/database.py`)
- [x] Live cart quantity controls (`+` / `-` / remove) and total amount calculation
- [x] Promo code validation (`BURGER10`, `BYTE5`)
- [x] SQLite persistence with automatic legacy table migration and order history
- [x] `src/burgerbyte/` package layout, `pyproject.toml`, and GitHub Actions CI

## In Progress / Next Up
- [ ] Add burger customization options (extra cheese, sauces, spice level)
- [ ] Add admin notification channel/chat ID for incoming confirmed orders
- [ ] Add order status workflow (`Confirmed` → `Preparing` → `Ready`)

## Backlog
- [ ] Telegram Payments / Stripe checkout integration
- [ ] Delivery address & pickup time slot selection
- [ ] Docker container (`Dockerfile` + `docker-compose.yml`) for 24/7 cloud hosting
