from datetime import date
from decimal import Decimal

import pytest

from sql_helpers import query

SCRIPT = "daily-report-0204-21-11-2026.sql"

# Orders 1-3 were placed on 2025-06-10: 90.00 + 90.00 + 32.00.
# Columns: rank, product name, quantity sold, revenue.
JUNE_2025_TOP_SELLERS = [
    (1, "Running Jacket", 3, Decimal("270.00")),
    (2, "Wireless Headphones", 1, Decimal("120.00")),
    (3, "Trail Running Shoes", 1, Decimal("80.00")),
    (4, "Leather Belt", 2, Decimal("50.00")),
    (5, "Slim Fit Chinos", 1, Decimal("45.00")),
    (6, "Classic Cotton T-Shirt", 2, Decimal("40.00")),
    (7, "Bluetooth Speaker", 1, Decimal("40.00")),
    (8, "Old Sneakers", 1, Decimal("35.00")),
    (9, "Running Socks", 4, Decimal("32.00")),
]

# Alice (customer 1) spent 300.00 + 255.00 in the past month. Bob spent 400.00, below the threshold.
# Order 10 is a cash order and is excluded by the INNER JOIN.
PAST_MONTH_OVER_500 = [("Alice Smith", Decimal("555.00"))]

# Columns: customer name, order count, total spent. Ordered by total spent.
PAST_MONTH_ORDER_COUNTS = [
    ("Cash Customer", 1, Decimal("600.00")),
    ("Alice Smith", 2, Decimal("555.00")),
    ("Bob Jones", 1, Decimal("400.00")),
]

# Category averages: Men's 36.25, Women's 57.50, Running Shoes 53.25, Electronics 80.00.
# The overall product average is 52.55, so Women's Clothing, Running Shoes and Electronics qualify.
CATEGORIES_ABOVE_AVERAGE = ["Electronics", "Running Shoes", "Women's Clothing"]

# Products priced above the average of their category, each listed once.
PRODUCTS_ABOVE_CATEGORY_AVERAGE = [
    (2, Decimal("45.00")),
    (3, Decimal("60.00")),
    (4, Decimal("80.00")),
    (6, Decimal("120.00")),
    (8, Decimal("55.00")),
    (10, Decimal("90.00")),
]


def test_daily_revenue_sums_orders_placed_that_day(db):
    rows = query(db, SCRIPT, ':start_date::date as "Day"', {"start_date": "2025-06-10"})

    assert rows == [(date(2025, 6, 10), 3, Decimal("212.00"))]


def test_daily_revenue_for_day_without_orders_is_zero_with_null_revenue(db):
    rows = query(db, SCRIPT, ':start_date::date as "Day"', {"start_date": "2025-06-11"})

    assert rows == [(date(2025, 6, 11), 0, None)]


def test_monthly_top_sellers_are_ranked_by_revenue_then_quantity(db):
    rows = query(db, SCRIPT, "FROM product prod", {"start_date": "2025-06-01"})

    assert rows == JUNE_2025_TOP_SELLERS


def test_monthly_top_sellers_cte_version_matches_plain_version(db):
    # The CTE version also selects product_id as its second column.
    rows = query(db, SCRIPT, "With top_selling_products as (", {"start_date": "2025-06-01"})

    assert [(rank, *rest) for rank, _product_id, *rest in rows] == JUNE_2025_TOP_SELLERS


@pytest.mark.parametrize(
    "marker",
    ["SELECT cst.customer_name, ord.total_spent", "WITH monthly_customer_totals AS"],
)
def test_customers_over_500_in_past_month_exclude_cash_orders(db, marker):
    assert query(db, SCRIPT, marker) == PAST_MONTH_OVER_500


def test_order_counts_per_customer_past_month_label_cash_orders(db):
    rows = query(db, SCRIPT, "SELECT COALESCE(cst.customer_name, 'Cash Customer') AS customer_name")

    assert rows == PAST_MONTH_ORDER_COUNTS


def test_union_order_count_version_matches_left_join_version(db):
    rows = query(db, SCRIPT, "'Cash Customer' AS customer_name")

    assert sorted(rows) == sorted(PAST_MONTH_ORDER_COUNTS)


def test_sale_history_version_matches_orders_version(db):
    rows = query(db, SCRIPT, "FROM sale_history sh")
    report_date = db.execute("SELECT CURRENT_DATE").fetchone()[0]

    assert sorted(rows) == sorted(
        [
            ("Alice Smith", 8, Decimal("555.00"), report_date),
            ("Cash Customer", 5, Decimal("600.00"), report_date),
        ]
    )


def test_categories_with_above_average_prices(db):
    rows = query(db, SCRIPT, "where category_id in (")

    assert sorted(name for (name,) in rows) == CATEGORIES_ABOVE_AVERAGE


def test_products_priced_above_their_category_average(db):
    rows = query(db, SCRIPT, "WITH category_avg AS (")

    assert sorted(rows) == PRODUCTS_ABOVE_CATEGORY_AVERAGE
