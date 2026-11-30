# Contributing to BurgerByte Bot

Thanks for contributing to BurgerByte Bot!

## Development Setup

```bash
python -m venv venv
.\venv\Scripts\Activate.ps1   # Windows PowerShell
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your Telegram bot token before running the bot locally.

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## Pull Request Checklist

- Keep secrets and `.env` files out of commits.
- Place new bot logic in `src/burgerbyte/` and tests in `tests/`.
- Ensure all unit tests pass locally before opening a pull request.
