import pytest

from sql_helpers import query

SCRIPT = "popular-product-recommendation-1860-05-12-2026.sql"
VENDOR_MARKER = "pp.vendor_id, pp.purchase_count"
CATEGORY_MARKER = "SELECT pp.product_id, pp.product_name, pp.category_id, pp.purchase_count"

# Columns for vendor-based results: product id, name, category id, vendor id, purchase count.
# Columns for category-based results: product id, name, category id, purchase count.
#
# Alice bought from categories 2, 3, 5, 6 and vendors 1, 2, 3. Products she already bought are excluded.
# Product 5 has no vendor, so only the category-based query returns it.
ALICE_VENDOR_RECS = [
    (10, "Running Jacket", 5, 3, 3),
    (9, "Leather Belt", 2, 1, 2),
    (11, "Bluetooth Speaker", 6, 2, 1),
]
ALICE_CATEGORY_RECS = [
    (5, "Running Socks", 5, 4),
    (10, "Running Jacket", 5, 3),
    (9, "Leather Belt", 2, 2),
    (11, "Bluetooth Speaker", 6, 1),
]

# Bob bought from category 3 and 5 at vendor 3. The only other product in category 5 has no vendor.
BOB_VENDOR_RECS = []
BOB_CATEGORY_RECS = [(5, "Running Socks", 5, 4)]

# Carol bought from category 2 and 6 at vendors 1 and 2. Her category recommendations exclude category 5.
CAROL_VENDOR_RECS = [
    (1, "Classic Cotton T-Shirt", 2, 1, 3),
    (2, "Slim Fit Chinos", 2, 2, 1),
]
CAROL_CATEGORY_RECS = [
    (6, "Wireless Headphones", 6, 7),
    (1, "Classic Cotton T-Shirt", 2, 3),
    (8, "Wool Sweater", 2, 2),
    (2, "Slim Fit Chinos", 2, 1),
]


@pytest.mark.parametrize(
    "customer_id, expected",
    [(1, ALICE_VENDOR_RECS), (2, BOB_VENDOR_RECS), (3, CAROL_VENDOR_RECS), (4, [])],
)
def test_vendor_based_recommendations(db, customer_id, expected):
    rows = query(db, SCRIPT, VENDOR_MARKER, {"customer_id": customer_id, "limit": 10})

    assert rows == expected


@pytest.mark.parametrize(
    "customer_id, expected",
    [(1, ALICE_CATEGORY_RECS), (2, BOB_CATEGORY_RECS), (3, CAROL_CATEGORY_RECS), (4, [])],
)
def test_category_based_recommendations(db, customer_id, expected):
    rows = query(db, SCRIPT, CATEGORY_MARKER, {"customer_id": customer_id, "limit": 10})

    assert rows == expected


def test_recommendation_limit_keeps_highest_purchase_counts(db):
    rows = query(db, SCRIPT, VENDOR_MARKER, {"customer_id": 1, "limit": 2})

    assert rows == ALICE_VENDOR_RECS[:2]


def test_product_popularity_counts_active_default_category_sales(db):
    # Product 7 is soft-deleted, so it is absent. Product 8 is counted only in its default category 2.
    rows = db.execute(
        "SELECT product_id, category_id, vendor_id, purchase_count "
        "FROM product_popularity ORDER BY product_id"
    ).fetchall()

    assert rows == [
        (1, 2, 1, 3),
        (2, 2, 2, 1),
        (3, 3, 3, 22),
        (4, 5, 3, 7),
        (5, 5, None, 4),
        (6, 6, 3, 7),
        (8, 2, 3, 2),
        (9, 2, 1, 2),
        (10, 5, 3, 3),
        (11, 6, 2, 1),
    ]


def test_refresh_function_picks_up_new_orders(db):
    db.execute("SELECT add_test_order(20, 4, LOCALTIMESTAMP, 0, 1200)")
    db.execute("SELECT add_test_order_item(20, 20, 6, 10, 120)")
    count_sql = "SELECT purchase_count FROM product_popularity WHERE product_id = 6 AND category_id = 6"

    assert db.execute(count_sql).fetchone()[0] == 7

    db.execute("SELECT refresh_product_popularity()")

    assert db.execute(count_sql).fetchone()[0] == 17
