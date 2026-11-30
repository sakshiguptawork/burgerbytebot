import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from burgerbyte import config, database, views
from burgerbyte.bot import build_application


class BurgerByteViewsAndConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "views_test.db"
        self.db_url = f"sqlite:///{self.db_path.as_posix()}"
        self.engine, self.session_factory = database.init_db(self.db_url)

    def tearDown(self):
        self.engine.dispose()
        self.tmpdir.cleanup()

    def test_view_builders_include_combos_and_totals(self):
        user_id = 303
        with self.session_factory() as db:
            database.add_to_cart(db, user_id, "combo_duo", delta=1)
            combos_text, _ = views.build_menu_view(db, "combo", user_id)
            cart_text, _ = views.build_cart_view(db, user_id)

        self.assertIn("Duo Feast Combo", combos_text)
        self.assertIn("$28.00", combos_text)
        self.assertIn("Duo Feast Combo × 1", cart_text)
        self.assertIn("Combo Savings: $8.00", cart_text)
        self.assertIn("Total Amount: $28.00", cart_text)

    def test_order_receipt_formatting(self):
        user_id = 404
        with self.session_factory() as db:
            database.add_to_cart(db, user_id, "burger", delta=2)
            database.apply_promo_code(db, user_id, "BYTE5")
            order = database.checkout_cart(db, user_id, customer_name="Tester")
        receipt = views.format_order_receipt(order)
        self.assertIn(f"Order #BB-{order.id:04d}", receipt)
        self.assertIn("Burger × 2", receipt)
        self.assertIn("Total Paid: $15.00", receipt)

    def test_env_token_loading_and_build_application(self):
        for py_file in Path("src/burgerbyte").glob("*.py"):
            content = py_file.read_text(encoding="utf-8")
            self.assertNotIn("AAEV2lQgooC0NFt", content)

        env_file = Path(self.tmpdir.name) / ".env"
        env_file.write_text("BOT_TOKEN=123456:TEST_TOKEN_VALUE\n", encoding="utf-8")
        with patch.dict(os.environ, {}, clear=True):
            config.load_env_file(env_file)
            self.assertEqual(os.environ.get("BOT_TOKEN"), "123456:TEST_TOKEN_VALUE")

        app = build_application(
            token="123456:TEST_TOKEN_VALUE", database_url=self.db_url
        )
        try:
            self.assertIn("session_factory", app.bot_data)
            self.assertGreaterEqual(len(app.handlers[0]), 15)
        finally:
            app.bot_data["db_engine"].dispose()


if __name__ == "__main__":
    unittest.main()
