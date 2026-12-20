from datetime import date
from decimal import Decimal

import pytest

SALE_HISTORY_COLUMNS = (
    "order_date, customer_id, customer_name, customer_address, "
    "product_id, product_name, product_quantity, product_price"
)


def test_single_item_cash_order_is_recorded_as_cash_customer(db):
    rows = db.execute(
        f"SELECT {SALE_HISTORY_COLUMNS} FROM sale_history WHERE order_date = DATE '2025-06-10' AND product_id = 5"
    ).fetchall()

    assert rows == [(date(2025, 6, 10), None, "Cash Customer", None, 5, "Running Socks", 4, Decimal("8.00"))]


def test_single_item_order_copies_customer_details(db):
    rows = db.execute(
        f"SELECT {SALE_HISTORY_COLUMNS} FROM sale_history WHERE order_date = DATE '2025-06-15'"
    ).fetchall()

    assert rows == [(date(2025, 6, 15), 1, "Alice Smith", "1 Main St", 6, "Wireless Headphones", 1, Decimal("120.00"))]


def test_multi_item_order_writes_one_row_per_item(db):
    # Order 6 (2025-07-03) has two items: product 8 and product 1.
    count = db.execute("SELECT count(*) FROM sale_history WHERE order_date = DATE '2025-07-03'").fetchone()[0]

    assert count == 2
