import os
import threading
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from dashboard import app


@pytest.fixture
def dashboard_server(monkeypatch):
    dsn = os.environ.get("DASHBOARD_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set DASHBOARD_TEST_DATABASE_URL to an isolated test database.")
    schema = "dashboard_test_" + uuid.uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        scoped_dsn = make_conninfo(dsn, options=f"-c search_path={schema}")
        with psycopg.connect(scoped_dsn) as conn:
            conn.execute((app.DIRECTORY.parent / "Data Model" / "sql" /
                          "create-ecommerce-product-0203-21-11-2026.sql").read_text(encoding="utf-8"))
            conn.execute("""
                INSERT INTO customer (customer_id, customer_name, customer_email, customer_password)
                VALUES (1, '<Alex>', 'alex@example.test', 'not-a-real-password'),
                       (2, 'Jamie', 'jamie@example.test', 'not-a-real-password');
                INSERT INTO category (category_id, category_name) VALUES (1, 'Home');
                INSERT INTO product (product_id, product_name, product_short_description,
                    product_long_description, product_quantity_on_hand, product_shipping_cost,
                    product_price, product_status)
                VALUES (1, 'Mug', 'Ceramic mug', 'Mug', 5, 0, 20, 'active'),
                       (2, 'Candle', 'Warm candle', 'Candle', 8, 0, 30, 'active'),
                       (3, 'Hidden', 'Old candle', 'Hidden', 0, 0, 99, 'deleted');
                INSERT INTO product_category (product_category_id, product_id, category_id, product_category_default)
                VALUES (1, 1, 1, true), (2, 2, 1, true), (3, 3, 1, true);
                INSERT INTO orders (order_id, order_customer_id, order_total_shipping_cost, order_total_cost, order_date)
                VALUES (1, 1, 0, 40, '2025-06-10'), (2, 2, 0, 30, '2025-06-10'),
                       (3, 1, 0, 600, CURRENT_DATE);
                INSERT INTO order_item (order_item_id, order_id, product_id, product_quantity, product_price, order_date)
                VALUES (1, 1, 1, 2, 20, '2025-06-10'), (2, 2, 2, 1, 30, '2025-06-10');
                CREATE MATERIALIZED VIEW product_popularity AS
                SELECT p.product_id, p.product_name, pc.category_id, SUM(oi.product_quantity) AS purchase_count
                FROM product p JOIN product_category pc USING (product_id) JOIN order_item oi USING (product_id)
                WHERE p.product_status = 'active' AND pc.product_category_default = true
                GROUP BY p.product_id, p.product_name, pc.category_id;
            """)
        monkeypatch.setenv("DATABASE_URL", scoped_dsn)
        server = app.ThreadingHTTPServer((app.HOST, 0), app.Handler)
        monkeypatch.setattr(app, "PORT", server.server_port)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
    finally:
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def get(url):
    with urlopen(url) as response:
        return response.read().decode("utf-8")


def test_customer_forms_scope_orders_search_and_escape_data(dashboard_server):
    page = get(dashboard_server + "/?customer_id=1&search=candle&category_id=1")
    assert "Good to see you, &lt;Alex&gt;" in page
    assert "<td>#1</td>" in page and "<td>#2</td>" not in page
    assert "2 x Mug" in page
    assert "<h3>Candle</h3>" in page
    assert "Warm candle" in page and "Old candle" not in page
    assert "not-a-real-password" not in page
    other = get(dashboard_server + "/?customer_id=2")
    assert "<td>#2</td>" in other and "<td>#1</td>" not in other
    assert "<h3>Mug</h3>" in other


def test_owner_report_dates_totals_and_customer_threshold(dashboard_server):
    page = get(dashboard_server + "/owner?day=2025-06-10&month=2025-06")
    assert "$70.00" in page
    assert "<strong>2</strong>" in page
    assert "1  Mug" in page and "$40.00" in page
    assert "&lt;Alex&gt;" in page and "$600.00" in page
    empty = get(dashboard_server + "/owner?day=2025-06-11&month=2024-01")
    assert "$0.00" in empty and "No results found." in empty


@pytest.mark.parametrize("path", [
    "/?customer_id=1%20OR%201%3D1",
    "/?customer_id=999",
    "/?category_id=1&category_id=2",
    "/owner?day=2025-02-30&month=2025-02",
])
def test_invalid_parameters_are_rejected(dashboard_server, path):
    with pytest.raises(HTTPError) as exc:
        get(dashboard_server + path)
    assert exc.value.code == 400


def test_untrusted_host_is_rejected(dashboard_server):
    request = Request(dashboard_server + "/", headers={"Host": "example.test"})
    with pytest.raises(HTTPError) as exc:
        urlopen(request)
    assert exc.value.code == 403
