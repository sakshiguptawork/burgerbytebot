import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import main


class BurgerByteDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_shop.db"
        self.db_url = f"sqlite:///{self.db_path.as_posix()}"
        self.engine, self.session_factory = database.init_db(self.db_url)

    def tearDown(self):
        self.engine.dispose()
        self.tmpdir.cleanup()

    def test_menu_seeded_with_singles_and_combos(self):
        with self.session_factory() as db:
            singles = database.get_menu_items(db, category="single")
            combos = database.get_menu_items(db, category="combo")
        self.assertGreaterEqual(len(singles), 3)
        self.assertGreaterEqual(len(combos), 3)
        combo_keys = {c.key for c in combos}
        self.assertIn("combo_classic", combo_keys)
        self.assertIn("combo_duo", combo_keys)

    def test_legacy_cart_migration_and_total_calculation(self):
        legacy_db = Path(self.tmpdir.name) / "legacy.db"
        conn = sqlite3.connect(legacy_db)
        conn.execute(
            "CREATE TABLE cart_items (id INTEGER PRIMARY KEY, user_id INTEGER, item_name VARCHAR, quantity INTEGER)"
        )
        conn.execute(
            "INSERT INTO cart_items (user_id, item_name, quantity) VALUES (42, 'burger', 2)"
        )
        conn.execute(
            "INSERT INTO cart_items (user_id, item_name, quantity) VALUES (42, 'fries', 1)"
        )
        conn.commit()
        conn.close()

        eng, factory = database.init_db(f"sqlite:///{legacy_db.as_posix()}")
        try:
            with factory() as db:
                summary = database.calculate_cart_summary(db, 42)
            # 2 burgers ($20.00) + 1 fries ($5.00) = $25.00 (2500 cents)
            self.assertEqual(summary["total_quantity"], 3)
            self.assertEqual(summary["subtotal_cents"], 2500)
            self.assertEqual(summary["total_cents"], 2500)
        finally:
            eng.dispose()

    def test_cart_add_increment_decrement_and_combos_total(self):
        user_id = 101
        with self.session_factory() as db:
            database.add_to_cart(db, user_id, "burger", delta=1)
            database.add_to_cart(db, user_id, "combo_classic", delta=2)
            summary = database.calculate_cart_summary(db, user_id)
            # $10.00 + 2 * $15.00 = $40.00; combo savings = 2 * $3.00 = $6.00
            self.assertEqual(summary["total_quantity"], 3)
            self.assertEqual(summary["subtotal_cents"], 4000)
            self.assertEqual(summary["combo_savings_cents"], 600)
            self.assertEqual(summary["total_cents"], 4000)

            # Decrement burger to zero removes it
            database.add_to_cart(db, user_id, "burger", delta=-1)
            summary = database.calculate_cart_summary(db, user_id)
            self.assertEqual(summary["total_quantity"], 2)
            self.assertEqual(summary["subtotal_cents"], 3000)

    def test_promo_codes_and_checkout_order_history(self):
        user_id = 202
        with self.session_factory() as db:
            database.add_to_cart(db, user_id, "combo_classic", delta=1)  # $15.00
            ok_min, _ = database.apply_promo_code(db, user_id, "BYTE5")
            self.assertFalse(ok_min)  # requires $20.00 minimum

            ok_pct, _ = database.apply_promo_code(db, user_id, "BURGER10")
            self.assertTrue(ok_pct)
            summary = database.calculate_cart_summary(db, user_id)
            self.assertEqual(summary["discount_cents"], 150)
            self.assertEqual(summary["total_cents"], 1350)

            order = database.checkout_cart(db, user_id, customer_name="Sakshi")
            self.assertIsNotNone(order)
            self.assertEqual(order.total_cents, 1350)
            self.assertEqual(len(order.items), 1)
            self.assertEqual(order.items[0].item_name, "Classic Combo")

            # Cart should now be empty and order persisted
            after_summary = database.calculate_cart_summary(db, user_id)
            self.assertEqual(after_summary["items"], [])
            orders = database.get_user_orders(db, user_id)
            self.assertEqual(len(orders), 1)
            self.assertEqual(orders[0].id, order.id)


class BurgerByteMainTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "main_test.db"
        self.engine, self.session_factory = database.init_db(
            f"sqlite:///{self.db_path.as_posix()}"
        )
        self._orig_session_local = main.session_local
        main.session_local = self.session_factory

    def tearDown(self):
        main.session_local = self._orig_session_local
        self.engine.dispose()
        self.tmpdir.cleanup()

    def test_view_builders_include_combos_and_totals(self):
        user_id = 303
        with self.session_factory() as db:
            database.add_to_cart(db, user_id, "combo_duo", delta=1)

        combos_text, _ = main.build_menu_view("combo", user_id)
        self.assertIn("Duo Feast Combo", combos_text)
        self.assertIn("$28.00", combos_text)

        cart_text, _ = main.build_cart_view(user_id)
        self.assertIn("Duo Feast Combo × 1", cart_text)
        self.assertIn("Combo Savings: $8.00", cart_text)
        self.assertIn("Total Amount: $28.00", cart_text)

    def test_env_token_loading_and_no_hardcoded_token(self):
        source = Path("main.py").read_text(encoding="utf-8")
        self.assertNotIn("AAEV2lQgooC0NFt", source)

        env_file = Path(self.tmpdir.name) / ".env"
        env_file.write_text("BOT_TOKEN=test_token_123\n", encoding="utf-8")
        with patch.dict(os.environ, {}, clear=True):
            main.load_env_file(env_file)
            self.assertEqual(os.environ.get("BOT_TOKEN"), "test_token_123")


if __name__ == "__main__":
    unittest.main()
