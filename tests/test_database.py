import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from burgerbyte import database


class BurgerByteDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_shop.db"
        self.engine, self.session_factory = database.init_db(
            f"sqlite:///{self.db_path.as_posix()}"
        )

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
            self.assertEqual(summary["total_quantity"], 3)
            self.assertEqual(summary["subtotal_cents"], 4000)
            self.assertEqual(summary["combo_savings_cents"], 600)
            self.assertEqual(summary["total_cents"], 4000)

            database.add_to_cart(db, user_id, "burger", delta=-1)
            summary = database.calculate_cart_summary(db, user_id)
            self.assertEqual(summary["total_quantity"], 2)
            self.assertEqual(summary["subtotal_cents"], 3000)

    def test_promo_codes_and_checkout_order_history(self):
        user_id = 202
        with self.session_factory() as db:
            database.add_to_cart(db, user_id, "combo_classic", delta=1)
            ok_min, _ = database.apply_promo_code(db, user_id, "BYTE5")
            self.assertFalse(ok_min)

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

            after_summary = database.calculate_cart_summary(db, user_id)
            self.assertEqual(after_summary["items"], [])
            orders = database.get_user_orders(db, user_id)
            self.assertEqual(len(orders), 1)
            self.assertEqual(orders[0].id, order.id)


if __name__ == "__main__":
    unittest.main()
