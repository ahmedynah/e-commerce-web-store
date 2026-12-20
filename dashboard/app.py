"""Local-only, read-only dashboard for the PostgreSQL demo database."""

import logging
import os
import re
from datetime import date
from decimal import Decimal
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs, urlsplit

import psycopg
from psycopg.rows import dict_row

DIRECTORY = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = 8000


def text(value):
    return escape(str(value), quote=True)


def money(value):
    return f"${(value if value is not None else Decimal('0')):,.2f}"


def positive_id(value, field):
    if not re.fullmatch(r"[0-9]{1,19}", value):
        raise ValueError(f"{field} must be a positive number.")
    number = int(value)
    if not 0 < number <= 9223372036854775807:
        raise ValueError(f"{field} must be a positive number.")
    return number


def option(value, label, selected):
    mark = " selected" if str(value) == str(selected) else ""
    return f'<option value="{text(value)}"{mark}>{text(label)}</option>'


def table_rows(rows, columns):
    if not rows:
        return f'<tr><td colspan="{columns}" class="subtle">No results found.</td></tr>'
    return "".join("<tr>" + "".join(f"<td>{text(cell)}</td>" for cell in row) + "</tr>" for row in rows)


def customer_page(conn, params):
    customers = conn.execute(
        "SELECT customer_id, customer_name FROM customer ORDER BY customer_name, customer_id"
    ).fetchall()
    customer_id = params.get("customer_id", "")
    if customer_id:
        customer_id = positive_id(customer_id, "Customer")
        selected = next((row for row in customers if row["customer_id"] == customer_id), None)
        if selected is None:
            raise ValueError("Customer not found.")
    else:
        selected = customers[0] if customers else None
        customer_id = selected["customer_id"] if selected else ""

    categories = conn.execute(
        "SELECT category_id, category_name FROM category ORDER BY category_name, category_id"
    ).fetchall()
    category_id = params.get("category_id", "")
    if category_id:
        category_id = positive_id(category_id, "Category")
        if not any(row["category_id"] == category_id for row in categories):
            raise ValueError("Category not found.")
    search = params.get("search", "").strip()
    if len(search) > 100:
        raise ValueError("Search must be at most 100 characters.")

    orders = []
    recommendations = []
    if selected:
        orders = conn.execute(
            """
            SELECT o.order_id, o.order_date, o.order_total_cost,
                   STRING_AGG(oi.product_quantity::text || ' x ' || p.product_name, ', '
                              ORDER BY oi.order_item_id) AS items
            FROM orders o
            LEFT JOIN order_item oi ON oi.order_id = o.order_id
            LEFT JOIN product p ON p.product_id = oi.product_id
            WHERE o.order_customer_id = %s
            GROUP BY o.order_id
            ORDER BY o.order_date DESC NULLS LAST, o.order_id DESC
            LIMIT 20
            """,
            (customer_id,),
        ).fetchall()
        recommendations = conn.execute(
            """
            WITH customer_purchases AS (
                SELECT DISTINCT oi.product_id, pc.category_id
                FROM order_item oi
                JOIN orders o USING (order_id)
                JOIN product_category pc USING (product_id)
                WHERE o.order_customer_id = %s AND pc.product_category_default = TRUE
            )
            SELECT pp.product_name, c.category_name, pp.purchase_count
            FROM product_popularity pp
            JOIN product p USING (product_id)
            JOIN category c ON c.category_id = pp.category_id
            WHERE pp.category_id IN (SELECT category_id FROM customer_purchases)
              AND NOT EXISTS (SELECT 1 FROM customer_purchases cp WHERE cp.product_id = pp.product_id)
              AND p.product_status = 'active'
            ORDER BY pp.purchase_count DESC, pp.product_id
            LIMIT 6
            """,
            (customer_id,),
        ).fetchall()

    products = conn.execute(
        """
        SELECT p.product_name, p.product_short_description, p.product_price,
               p.product_quantity_on_hand
        FROM product p
        WHERE p.product_status = 'active'
          AND (%s = '' OR to_tsvector('english', coalesce(p.product_name, '') || ' ' ||
               coalesce(p.product_short_description, '')) @@ plainto_tsquery('english', %s))
          AND (%s::bigint IS NULL OR EXISTS (
              SELECT 1 FROM product_category pc
              WHERE pc.product_id = p.product_id AND pc.category_id = %s
          ))
        ORDER BY p.product_name, p.product_id
        LIMIT 50
        """,
        (search, search, category_id or None, category_id or None),
    ).fetchall()
    order_rows = [
        (f"#{row['order_id']}", row["order_date"].strftime("%Y-%m-%d") if row["order_date"] else "Unknown",
         row["items"] or "No items", money(row["order_total_cost"]))
        for row in orders
    ]
    cards = "".join(
        '<article class="card product-card"><div class="product-art art-sage" aria-hidden="true">&#10043;</div>'
        f'<div class="product-copy"><span class="pill">{text(row["category_name"])}</span>'
        f'<h3>{text(row["product_name"])}</h3><p>{text(row["purchase_count"])} purchased</p></div></article>'
        for row in recommendations
    )
    return Template((DIRECTORY / "index.html").read_text(encoding="utf-8")).substitute(
        greeting=text(f"Good to see you, {selected['customer_name']}" if selected else "Welcome to Goodstore"),
        customer_options="".join(option(row["customer_id"], row["customer_name"], customer_id) for row in customers)
        or '<option value="">No customers available</option>',
        customer_id=text(customer_id),
        orders=table_rows(order_rows, 4),
        recommendations=cards or '<p class="subtle">No recommendations found for this customer.</p>',
        category_options=option("", "All categories", category_id)
        + "".join(option(row["category_id"], row["category_name"], category_id) for row in categories),
        search=text(search),
        products=table_rows(
            [(row["product_name"], row["product_short_description"], money(row["product_price"]),
              row["product_quantity_on_hand"]) for row in products], 4
        ),
    )


def owner_page(conn, params):
    today = date.today()
    day = params.get("day", today.isoformat())
    month = params.get("month", today.strftime("%Y-%m"))
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) or not re.fullmatch(r"\d{4}-\d{2}", month):
            raise ValueError
        date.fromisoformat(day)
        month_start = date.fromisoformat(month + "-01")
    except ValueError as exc:
        raise ValueError("Choose a valid report day and sales month.") from exc

    daily = conn.execute(
        """
        SELECT COUNT(*) AS order_count, SUM(order_total_cost) AS revenue
        FROM orders
        WHERE order_date >= %s::date AND order_date < %s::date + INTERVAL '1 day'
        """, (day, day)
    ).fetchone()
    top = conn.execute(
        """
        WITH top_selling_products AS (
            SELECT oi.product_id, SUM(oi.product_quantity) AS quantity,
                   SUM(oi.product_quantity * oi.product_price) AS revenue
            FROM order_item oi
            WHERE oi.order_date >= %s::date AND oi.order_date < %s::date + INTERVAL '1 month'
            GROUP BY oi.product_id
        )
        SELECT DENSE_RANK() OVER (ORDER BY tsp.revenue DESC, tsp.quantity DESC) AS rank,
               p.product_name, tsp.quantity, tsp.revenue
        FROM product p JOIN top_selling_products tsp USING (product_id)
        ORDER BY rank, p.product_id
        """, (month_start, month_start)
    ).fetchall()
    customers = conn.execute(
        """
        WITH monthly_customer_totals AS (
            SELECT order_customer_id, SUM(order_total_cost) AS total_spent
            FROM orders WHERE order_date >= CURRENT_DATE - INTERVAL '1 month'
            GROUP BY order_customer_id HAVING SUM(order_total_cost) > 500
        )
        SELECT c.customer_name, m.total_spent
        FROM monthly_customer_totals m JOIN customer c ON m.order_customer_id = c.customer_id
        ORDER BY m.total_spent DESC, c.customer_id
        """
    ).fetchall()
    categories = conn.execute(
        """
        SELECT c.category_name FROM category c
        WHERE c.category_id IN (
            SELECT pc.category_id FROM product_category pc JOIN product p USING (product_id)
            GROUP BY pc.category_id
            HAVING AVG(p.product_price) > (SELECT AVG(product_price) FROM product)
        )
        ORDER BY c.category_name, c.category_id
        """
    ).fetchall()
    return Template((DIRECTORY / "owner.html").read_text(encoding="utf-8")).substitute(
        day=text(day), month=text(month), revenue=text(money(daily["revenue"])),
        order_count=text(daily["order_count"]),
        top_products=table_rows([(f'{row["rank"]}  {row["product_name"]}', row["quantity"],
                                  money(row["revenue"])) for row in top], 3),
        customers=table_rows([(row["customer_name"], money(row["total_spent"])) for row in customers], 2),
        categories="".join(f'<span class="category-chip">{text(row["category_name"])}</span>' for row in categories)
        or '<span class="subtle">No categories found.</span>',
    )


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, content_type="text/html; charset=utf-8"):
        body = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; form-action 'self'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.client_address[0] != HOST or self.headers.get("Host", "") not in (
            f"{HOST}:{PORT}", f"localhost:{PORT}"
        ):
            self.respond(403, "Local access only.", "text/plain; charset=utf-8")
            return
        url = urlsplit(self.path)
        if url.path == "/styles.css":
            self.respond(200, (DIRECTORY / "styles.css").read_text(encoding="utf-8"), "text/css; charset=utf-8")
            return
        if url.path not in ("/", "/owner"):
            self.respond(404, "Page not found.", "text/plain; charset=utf-8")
            return
        try:
            parsed = parse_qs(url.query, keep_blank_values=True, max_num_fields=10)
            if any(len(values) != 1 for values in parsed.values()):
                raise ValueError("Duplicate parameters are not allowed.")
            params = {key: values[0] for key, values in parsed.items()}
            with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn:
                conn.execute("SET TRANSACTION READ ONLY")
                html = customer_page(conn, params) if url.path == "/" else owner_page(conn, params)
            self.respond(200, html)
        except ValueError as exc:
            self.respond(400, text(exc))
        except psycopg.Error:
            logging.exception("Dashboard database query failed")
            self.respond(503, "Database unavailable or schema incomplete. Check server logs and setup.")


def main():
    if not os.environ.get("DATABASE_URL"):
        raise SystemExit("Set DATABASE_URL before starting the dashboard.")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Local demo running at http://{HOST}:{PORT} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
