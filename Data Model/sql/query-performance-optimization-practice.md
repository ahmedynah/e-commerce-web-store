# Query Performance Optimization Practice

Each example below shows the original query, its `EXPLAIN ANALYZE` plan, the optimization applied (indexes or a materialized view), and the plan after optimization. Timings are the `Execution Time` reported by PostgreSQL.
----
### Disclaimer
The queries and optimizations shown here are for practice purposes and may not reflect the best possible performance strategies for all scenarios. Execution times are specific to the dataset and environment used during testing and may vary in different contexts.
I used docker for running the PostgreSQL instance.
Data models below are different than the already mentioned and used in the docs and  do not reflect the tables found in ./create-ecommerce-product-0203-21-11-2026.sql
----
## Performance Matrix

| Query | SQL before optimization | Execution time before optimization | Optimization query | Rewrite query | SQL after optimization | Execution time after optimization |
|---|---|---|---|---|---|---|
| Total number of products in each category | `EXPLAIN ANALYZE SELECT category_id, COUNT(*) AS total_products FROM products GROUP BY category_id;` | 549.318 ms | `CREATE INDEX category_id_idx ON product(category_id);` | None (same query) | `EXPLAIN ANALYZE SELECT category_id, COUNT(*) AS total_products FROM products GROUP BY category_id;` | 201.859 ms |
| Top 10 customers by total spending | `EXPLAIN ANALYZE SELECT o.customer_id, SUM(total_amount) AS total_spending FROM orders o GROUP BY o.customer_id ORDER BY SUM(total_amount) DESC LIMIT 10;` | 10216.274 ms | `CREATE INDEX customer_id_total_amount_idx ON orders(customer_id) INCLUDE (total_amount);` | None (same query) | `EXPLAIN ANALYZE SELECT o.customer_id, SUM(total_amount) AS total_spending FROM orders o GROUP BY o.customer_id ORDER BY SUM(total_amount) DESC LIMIT 10;` | 5237.413 ms |
| Top 10 customers by total spending (materialized view) | `EXPLAIN ANALYZE SELECT o.customer_id, SUM(total_amount) AS total_spending FROM orders o GROUP BY o.customer_id ORDER BY SUM(total_amount) DESC LIMIT 10;` | 5237.413 ms (index step above) | `CREATE MATERIALIZED VIEW top_customers_mv AS SELECT customer_id, count(*), SUM(total_amount) AS total_spending FROM orders GROUP BY customer_id order by count(*) desc;` + `CREATE INDEX idx_top_customers_spending ON top_customers_mv(total_spending DESC);` | `SELECT customer_id, total_spending FROM top_customers_mv ORDER BY total_spending DESC LIMIT 10;` | `EXPLAIN ANALYZE SELECT customer_id, total_spending FROM top_customers_mv ORDER BY total_spending DESC LIMIT 10;` | 0.104 ms |
| 1000 most recent orders with customer information | `SELECT o.order_id, o.total_amount, o.order_date, c.first_name, c.last_name, c.email FROM orders o JOIN customer c USING (customer_id) ORDER BY o.order_date DESC LIMIT 1000;` | 5315.124 ms | `CREATE INDEX orders_order_date_desc_idx ON orders (order_date DESC) INCLUDE (customer_id, order_id, total_amount);` + `CREATE INDEX customer_id_covering_idx ON customer (customer_id) INCLUDE (first_name, last_name, email);` | Concatenates first and last name into one column | `EXPLAIN ANALYZE SELECT o.order_id, o.total_amount, o.order_date, c.first_name \|\| ' ' \|\| c.last_name, c.email FROM orders o JOIN customer c USING (customer_id) ORDER BY o.order_date DESC LIMIT 1000;` | 2.189 ms |
| Products with stock quantity below 10 | `EXPLAIN ANALYZE SELECT product_id, stock_quantity FROM product p WHERE p.stock_quantity < 10;` | 367.788 ms | `CREATE INDEX product_stock_quantity_idx ON product (stock_quantity) INCLUDE (product_id);` | None (same query) | `EXPLAIN ANALYZE SELECT product_id, stock_quantity FROM product p WHERE p.stock_quantity < 10;` | 13.250 ms |
| Revenue generated from each product category | `EXPLAIN ANALYZE WITH product_sales AS ( SELECT product_id, SUM(unit_price * quantity) AS revenue FROM order_details GROUP BY product_id ) SELECT c.category_id, SUM(ps.revenue) AS total_revenue FROM category c LEFT JOIN product p USING (category_id) LEFT JOIN product_sales ps USING (product_id) GROUP BY c.category_id;` | 23426.239 ms | `CREATE INDEX order_details_product_id_idx ON order_details (product_id) INCLUDE (unit_price, quantity);` + `CREATE INDEX product_prod_cat_idx ON product (product_id) INCLUDE (category_id);` | None (same query) | `EXPLAIN ANALYZE WITH product_sales AS ( SELECT product_id, SUM(unit_price * quantity) AS revenue FROM order_details GROUP BY product_id ) SELECT c.category_id, SUM(ps.revenue) AS total_revenue FROM category c LEFT JOIN product p USING (category_id) LEFT JOIN product_sales ps USING (product_id) GROUP BY c.category_id;` | 15514.354 ms |

> The "SQL" columns show each query on one line so it fits in a table cell. The formatted, multi-line versions are in the sections below.
>
> The materialized view rewrite is inferred from the plan, which scans `top_customers_mv` directly. The original file did not include the rewritten SQL.
>
> The "1000 most recent orders" rewrite changes the output shape: the name columns are combined into one column.
>
> The materialized view timing (0.104 ms) and plan were measured with the earlier view definition, which had no `count(*)` column. Re-run the `EXPLAIN ANALYZE` after the change to update them.

---

## 1. Total Number of Products in Each Category

### Query

```sql
EXPLAIN ANALYZE SELECT category_id, COUNT(*) AS total_products
FROM products
GROUP BY category_id;
```

### Plan Before Optimization

```text
Finalize HashAggregate  (cost=109468.11..110451.60 rows=98349 width=12) (actual time=532.532..546.764 rows=100000.00 loops=1)
  Group Key: category_id
  Batches: 5  Memory Usage: 8249kB  Disk Usage: 240kB
  Buffers: shared hit=2283 read=49168, temp read=46 written=92
  ->  Gather  (cost=83700.63..108287.92 rows=236038 width=12) (actual time=434.341..465.003 rows=300000.00 loops=1)
        Workers Planned: 2
        Workers Launched: 2
        Buffers: shared hit=2283 read=49168, temp read=22 written=45
        ->  Partial HashAggregate  (cost=82700.63..83684.12 rows=98349 width=12) (actual time=420.267..436.988 rows=100000.00 loops=3)
              Group Key: category_id
              Batches: 1  Memory Usage: 6169kB
              Buffers: shared hit=2283 read=49168, temp read=22 written=45
              Worker 0:  Batches: 5  Memory Usage: 8249kB  Disk Usage: 232kB
              Worker 1:  Batches: 1  Memory Usage: 6169kB
              ->  Parallel Seq Scan on product p  (cost=0.00..72284.09 rows=2083309 width=4) (actual time=0.104..119.112 rows=1666666.67 loops=3)
                    Buffers: shared hit=2283 read=49168
Planning:
  Buffers: shared hit=7
Planning Time: 0.090 ms
Execution Time: 549.318 ms
```

### Optimization

The `category_id` column is used for grouping, so an index lets the database avoid a full table scan.

```sql
CREATE INDEX category_id_idx ON product(category_id);
VACUUM ANALYZE product;
```

### Plan After Optimization

```sql
EXPLAIN ANALYZE SELECT category_id, COUNT(*) AS total_products
FROM products
GROUP BY category_id;
```

```text
Finalize HashAggregate  (cost=100563.63..101550.54 rows=98691 width=12) (actual time=188.702..199.552 rows=100000.00 loops=1)
  Group Key: category_id
  Batches: 1  Memory Usage: 6169kB
  Buffers: shared hit=204350
  ->  Gather  (cost=1000.43..99379.34 rows=236858 width=12) (actual time=0.185..168.270 rows=100000.00 loops=1)
        Workers Planned: 2
        Workers Launched: 2
        Buffers: shared hit=204350
        ->  Partial GroupAggregate  (cost=0.43..74693.54 rows=98691 width=12) (actual time=0.026..175.357 rows=33333.33 loops=3)
              Group Key: category_id
              Buffers: shared hit=204350
              ->  Parallel Index Only Scan using category_id_idx on product p  (cost=0.43..63290.67 rows=2083192 width=4) (actual time=0.015..97.936 rows=1666666.67 loops=3)
                    Heap Fetches: 0
                    Index Searches: 1
                    Buffers: shared hit=204350
Planning:
  Buffers: shared hit=17
Planning Time: 0.103 ms
Execution Time: 201.859 ms
```

### Bottleneck and Impact

**Bottleneck:** The planner used a Parallel Seq Scan over the whole `product` table (about 1.67 million rows per worker, 51,451 pages read from disk). The HashAggregate then spilled to disk (`Batches: 5`, `Disk Usage: 240kB`, temp files written).

**How the index helped:** `category_id_idx` lets the planner use a Parallel Index Only Scan. It reads only the indexed column and needs no heap fetches (`Heap Fetches: 0`). The rows arrive in `category_id` order, so the aggregate runs as a GroupAggregate with no hash table and no temp files. Execution time dropped from 549.318 ms to 201.859 ms. Buffer hits rose to 204,350, but they are all in-memory hits, which cost far less than the disk reads and temp I/O they replaced.

---

## 2. Top Customers by Total Spending

### Query

```sql
EXPLAIN ANALYZE SELECT o.customer_id, SUM(total_amount) AS total_spending
FROM orders o
GROUP BY o.customer_id
ORDER BY SUM(total_amount) DESC
LIMIT 10;
```

### Plan Before Optimization

```text
Limit  (cost=1740788.48..1740788.51 rows=10 width=8) (actual time=10182.564..10182.566 rows=10.00 loops=1)
  Buffers: shared hit=853 read=126555, temp read=67202 written=138888
  ->  Sort  (cost=1740788.48..1751236.38 rows=4179160 width=8) (actual time=10182.562..10182.563 rows=10.00 loops=1)
        Sort Key: (sum(total_amount)) DESC
        Sort Method: top-N heapsort  Memory: 25kB
        Buffers: shared hit=853 read=126555, temp read=67202 written=138888
        ->  HashAggregate  (cost=1452433.70..1650478.34 rows=4179160 width=8) (actual time=6493.615..9729.948 rows=5000000.00 loops=1)
              Group Key: customer_id
              Planned Partitions: 64  Batches: 65  Memory Usage: 8473kB  Disk Usage: 584920kB
              Buffers: shared hit=853 read=126555, temp read=67202 written=138888
              ->  Seq Scan on orders o  (cost=0.00..327411.88 rows=20000388 width=8) (actual time=0.011..1065.714 rows=20000000.00 loops=1)
                    Buffers: shared hit=853 read=126555
Planning:
  Buffers: shared hit=25 read=1
Planning Time: 0.451 ms
Execution Time: 10216.274 ms
```

### Optimization

A covering index on `(customer_id)` that includes `total_amount` allows an index-only scan.

```sql
CREATE INDEX customer_id_total_amount_idx ON orders(customer_id) INCLUDE (total_amount);
VACUUM ANALYZE orders;
```

### Plan After Optimization

```sql
EXPLAIN ANALYZE SELECT o.customer_id, SUM(total_amount) AS total_spending
FROM orders o
GROUP BY o.customer_id
ORDER BY SUM(total_amount) DESC
LIMIT 10;
```

```text
Limit  (cost=765204.02..765204.05 rows=10 width=8) (actual time=5237.389..5237.393 rows=10.00 loops=1)
  Buffers: shared hit=19611488 read=54647
  ->  Sort  (cost=765204.02..776726.94 rows=4609168 width=8) (actual time=5237.387..5237.389 rows=10.00 loops=1)
        Sort Key: (sum(total_amount)) DESC
        Sort Method: top-N heapsort  Memory: 25kB
        Buffers: shared hit=19611488 read=54647
        ->  GroupAggregate  (cost=0.44..665601.56 rows=4609168 width=8) (actual time=0.084..4782.716 rows=5000000.00 loops=1)
              Group Key: customer_id
              Buffers: shared hit=19611488 read=54647
              ->  Index Only Scan using customer_id_total_amount_idx on orders o  (cost=0.44..519509.52 rows=20000072 width=8) (actual time=0.076..3066.776 rows=20000000.00 loops=1)
                    Heap Fetches: 0
                    Index Searches: 1
                    Buffers: shared hit=19611488 read=54647
Planning:
  Buffers: shared hit=20
Planning Time: 0.136 ms
Execution Time: 5237.413 ms
```

### Further Optimization: Materialized View

Pre-computing the totals lets `LIMIT 10` read the top rows from an index without aggregating every order.

```sql
CREATE MATERIALIZED VIEW top_customers_mv AS
SELECT customer_id, count(*), SUM(total_amount) AS total_spending
FROM orders
GROUP BY customer_id
order by count(*) desc;

-- Index the pre-calculated sum so LIMIT 10 stops immediately
CREATE INDEX idx_top_customers_spending ON top_customers_mv(total_spending DESC);

VACUUM ANALYZE orders;
VACUUM ANALYZE top_customers_mv;
```

Rewritten query:

```sql
EXPLAIN ANALYZE SELECT customer_id, total_spending
FROM top_customers_mv
ORDER BY total_spending DESC
LIMIT 10;
```

```text
Limit  (cost=0.43..0.86 rows=10 width=8) (actual time=0.066..0.096 rows=10.00 loops=1)
  Buffers: shared read=13
  ->  Index Scan using idx_top_customers_spending on top_customers_mv  (cost=0.43..214203.76 rows=5000000 width=8) (actual time=0.065..0.094 rows=10.00 loops=1)
        Index Searches: 1
        Buffers: shared read=13
Planning:
  Buffers: shared hit=9
Planning Time: 0.069 ms
Execution Time: 0.104 ms
```

### Bottleneck and Impact

**Bottleneck:** The query has to sort every order by `order_date`, but the planner had no index for that. It scanned all 20 million `orders` rows, joined them to the full `customer` table with a Parallel Hash Join that spilled to temp files (`Batches: 64`), and then ran a top-N sort. The 5.3 s runtime was spent almost entirely on this full scan and spill.

**Materialized view step:** The totals are computed once and stored. The index on `total_spending DESC` returns the top 10 rows directly, so the query reads 13 pages and finishes in 0.104 ms. The `ORDER BY count(*) DESC` in the view definition does not change this. A materialized view stores rows in no guaranteed order, and the index is what makes the top 10 fast. The timing and plan were measured with the earlier definition, which had no `count(*)` column, so re-run them to confirm. The trade-off is that the view is a snapshot. It must be refreshed (`REFRESH MATERIALIZED VIEW top_customers_mv;`) to include new orders.

**How the index step helped:** `customer_id_total_amount_idx` lets the planner use an Index Only Scan that returns rows already grouped by `customer_id`. This switches the aggregate to a GroupAggregate, which needs no hash spill and no temp files. Disk page reads fell from 126,555 to 54,647, and execution time dropped from 10216.274 ms to 5237.413 ms. The query still aggregates all 20 million rows on every run, so this is only a partial fix, which is why the materialized view was needed.

---

## 3. 1000 Most Recent Orders with Customer Information

### Query

```sql
SELECT o.order_id, o.total_amount, o.order_date, c.first_name, c.last_name, c.email
FROM orders o
    JOIN customer c
    USING (customer_id)
ORDER BY o.order_date DESC
LIMIT 1000;
```

### Plan Before Optimization

```text
Limit  (cost=1027185.19..1027301.65 rows=1000 width=71) (actual time=5197.240..5315.070 rows=1000.00 loops=1)
  Buffers: shared hit=211 read=192890, temp read=150937 written=151576
  ->  Gather Merge  (cost=1027185.19..3356523.04 rows=20000071 width=71) (actual time=5197.238..5315.028 rows=1000.00 loops=1)
        Workers Planned: 2
        Workers Launched: 2
        Buffers: shared hit=211 read=192890, temp read=150937 written=151576
        ->  Sort  (cost=1026185.16..1047018.57 rows=8333363 width=71) (actual time=5171.659..5171.690 rows=830.00 loops=3)
              Sort Key: o.order_date DESC
              Sort Method: top-N heapsort  Memory: 181kB
              Buffers: shared hit=211 read=192890, temp read=150937 written=151576
              Worker 0:  Sort Method: top-N heapsort  Memory: 181kB
              Worker 1:  Sort Method: top-N heapsort  Memory: 181kB
              ->  Parallel Hash Join  (cost=132911.95..569275.86 rows=8333363 width=71) (actual time=2275.977..4166.366 rows=6666666.67 loops=3)
                    Hash Cond: (o.customer_id = c.customer_id)
                    Buffers: shared hit=195 read=192890, temp read=150937 written=151576
                    ->  Parallel Seq Scan on orders o  (cost=0.00..210722.63 rows=8333363 width=23) (actual time=0.897..525.477 rows=6666666.67 loops=3)
                          Buffers: shared hit=94 read=127295
                    ->  Parallel Hash  (cost=86527.98..86527.98 rows=2083198 width=49) (actual time=572.117..572.118 rows=1666666.67 loops=3)
                          Buckets: 131072  Batches: 64  Memory Usage: 7776kB
                          Buffers: shared hit=101 read=65595, temp written=43636
                          ->  Parallel Seq Scan on customer c  (cost=0.00..86527.98 rows=2083198 width=49) (actual time=0.093..202.633 rows=1666666.67 loops=3)
                                Buffers: shared hit=101 read=65595
Planning Time: 0.098 ms
Execution Time: 5315.124 ms
```

### Optimization

An index on `order_date` lets the database read the newest orders directly, and a covering index on `customer` lets each join lookup avoid the heap.

```sql
CREATE INDEX orders_order_date_desc_idx
ON orders (order_date DESC)
INCLUDE (customer_id, order_id, total_amount);

CREATE INDEX customer_id_covering_idx
ON customer (customer_id)
INCLUDE (first_name, last_name, email);
```

### Rewritten Query and Plan After Optimization

The rewritten query combines the name columns into one expression.

```sql
EXPLAIN ANALYZE SELECT o.order_id, o.total_amount, o.order_date, c.first_name || ' ' || c.last_name, c.email
FROM orders o
    JOIN customer c
    USING (customer_id)
ORDER BY o.order_date DESC
LIMIT 1000;
```

```text
Limit  (cost=0.99..510.19 rows=1000 width=71) (actual time=0.744..2.134 rows=1000.00 loops=1)
  Buffers: shared hit=2995 read=15
  ->  Nested Loop  (cost=0.99..10183840.56 rows=20000000 width=71) (actual time=0.743..2.087 rows=1000.00 loops=1)
        Buffers: shared hit=2995 read=15
        ->  Index Only Scan using orders_order_date_desc_idx on orders o  (cost=0.56..696608.56 rows=20000000 width=23) (actual time=0.727..0.893 rows=1000.00 loops=1)
              Heap Fetches: 0
              Index Searches: 1
              Buffers: shared hit=1 read=8
        ->  Index Only Scan using customer_id_covering_idx on customer c  (cost=0.43..0.46 rows=1 width=49) (actual time=0.001..0.001 rows=1.00 loops=1000)
              Index Cond: (customer_id = o.customer_id)
              Heap Fetches: 0
              Index Searches: 1000
              Buffers: shared hit=2994 read=7
Planning:
  Buffers: shared hit=58 read=7 dirtied=1
Planning Time: 4.623 ms
Execution Time: 2.189 ms
```

### Bottleneck and Impact

**Bottleneck:** Without an index on `order_date`, the planner scanned the whole `orders` table and then sorted the joined rows to find the newest 1,000. The join also used a Parallel Hash Join that spilled to temp files, because the full `customer` table had to be hashed. Most of the 5.3 s was spent on these scans, the hash spill, and the sort.

**How the indexes helped:** `orders_order_date_desc_idx` returns orders already sorted by `order_date DESC`. The `LIMIT 1000` then stops after the first 1,000 index entries, so no full scan or sort is needed. The join becomes a Nested Loop that looks up each order's customer through `customer_id_covering_idx`. That is 1,000 index-only lookups with no heap fetches. Execution time dropped from 5315.124 ms to 2.189 ms.

**Rewrite:** Concatenating `c.first_name || ' ' || c.last_name` does not explain the speedup. The indexes do. The concatenation only changes the output to a single name column.

---

## 4. Products with Low Stock Quantity

### Query

Find products with fewer than 10 units in stock.

```sql
EXPLAIN ANALYZE SELECT product_id, stock_quantity
FROM product p
WHERE p.stock_quantity < 10;
```

### Plan Before Optimization

```text
Gather  (cost=1000.00..87658.67 rows=91660 width=8) (actual time=1.216..365.237 rows=95000.00 loops=1)
  Workers Planned: 2
  Workers Launched: 2
  Buffers: shared read=51451
  ->  Parallel Seq Scan on product p  (cost=0.00..77492.67 rows=38192 width=8) (actual time=0.538..321.263 rows=31666.67 loops=3)
        Filter: (stock_quantity < 10)
        Rows Removed by Filter: 1635000
        Buffers: shared read=51451
Planning:
  Buffers: shared hit=6
Planning Time: 0.065 ms
Execution Time: 367.788 ms
```

### Optimization

A covering index on `stock_quantity` that includes `product_id` supports an index-only scan.

```sql
CREATE INDEX product_stock_quantity_idx ON product (stock_quantity) INCLUDE (product_id);
VACUUM ANALYZE product;
```

### Plan After Optimization

```sql
EXPLAIN ANALYZE SELECT product_id, stock_quantity
FROM product p
WHERE p.stock_quantity < 10;
```

```text
Index Only Scan using product_stock_quantity_idx on product p  (cost=0.43..2546.13 rows=89240 width=8) (actual time=0.071..10.547 rows=95000.00 loops=1)
  Index Cond: (stock_quantity < 10)
  Heap Fetches: 0
  Index Searches: 1
  Buffers: shared hit=20 read=262
Planning:
  Buffers: shared hit=28
Planning Time: 0.121 ms
Execution Time: 13.250 ms
```

### Bottleneck and Impact

**Bottleneck:** The filter `stock_quantity < 10` had no index, so a Parallel Seq Scan read the whole `product` table (51,451 pages). It then discarded about 1.6 million rows per worker (`Rows Removed by Filter: 1635000`).

**How the index helped:** `product_stock_quantity_idx` lets the planner jump directly to the rows where `stock_quantity < 10`. Because `product_id` is included in the index, the Index Only Scan returns both columns without reading the table (`Heap Fetches: 0`). Page reads fell from 51,451 to 282. Execution time dropped from 367.788 ms to 13.250 ms. The query still returns 95,000 rows, so the gain comes from avoiding table reads, not from returning fewer rows.

---

## 5. Revenue Generated from Each Product Category

### Query

```sql
EXPLAIN ANALYZE WITH product_sales AS (
    SELECT
        product_id,
        SUM(unit_price * quantity) AS revenue
    FROM order_details
    GROUP BY product_id
)
SELECT
    c.category_id,
    SUM(ps.revenue) AS total_revenue
FROM category c
LEFT JOIN product p
    USING (category_id)
LEFT JOIN product_sales ps
    USING (product_id)
GROUP BY c.category_id;
```

### Plan Before Optimization

```text
HashAggregate  (cost=5041845.49..5042845.49 rows=100000 width=12) (actual time=23342.244..23362.925 rows=100000.00 loops=1)
  Group Key: c.category_id
  Batches: 5  Memory Usage: 8249kB  Disk Usage: 3584kB
  Buffers: shared hit=13446 read=357154, temp read=291311 written=529711
  ->  Hash Right Join  (cost=4568079.32..5017335.04 rows=4902089 width=12) (actual time=14736.904..22030.309 rows=5000000.00 loops=1)
        Hash Cond: (p.category_id = c.category_id)
        Buffers: shared hit=13446 read=357154, temp read=290929 written=528976
        ->  Hash Right Join  (cost=4565192.32..4946678.13 rows=4999739 width=12) (actual time=14721.256..20586.677 rows=5000000.00 loops=1)
              Hash Cond: (ps.product_id = p.product_id)
              Buffers: shared hit=12809 read=357154, temp read=290929 written=528976
              ->  Subquery Scan on ps  (cost=4381716.19..4619641.31 rows=5477413 width=12) (actual time=13663.451..17069.507 rows=5000000.00 loops=1)
                    Buffers: shared hit=289 read=318223, temp read=255420 written=493467
                    ->  Finalize HashAggregate  (cost=4381716.19..4564867.18 rows=5477413 width=12) (actual time=13663.450..16798.563 rows=5000000.00 loops=1)
                          Group Key: order_details.product_id
                          Planned Partitions: 64  Batches: 65  Memory Usage: 8217kB  Disk Usage: 520160kB
                          Buffers: shared hit=289 read=318223, temp read=255420 written=493467
                          ->  Gather  (cost=1966747.80..3539563.95 rows=13145791 width=12) (actual time=6436.442..10646.621 rows=14842320.00 loops=1)
                                Workers Planned: 2
                                Workers Launched: 2
                                Buffers: shared hit=289 read=318223, temp read=191084 written=382075
                                ->  Partial HashAggregate  (cost=1965747.80..2223984.85 rows=5477413 width=12) (actual time=6427.985..9912.867 rows=4947440.00 loops=3)
                                      Group Key: order_details.product_id
                                      Planned Partitions: 64  Batches: 65  Memory Usage: 8729kB  Disk Usage: 519904kB
                                      Buffers: shared hit=289 read=318223, temp read=191084 written=382075
                                      Worker 0:  Batches: 65  Memory Usage: 8729kB  Disk Usage: 519984kB
                                      Worker 1:  Batches: 65  Memory Usage: 8985kB  Disk Usage: 519928kB
                                      ->  Parallel Seq Scan on order_details  (cost=0.00..526858.03 rows=20834603 width=12) (actual time=0.091..917.553 rows=16666666.67 loops=3)
                                            Buffers: shared hit=289 read=318223
              ->  Hash  (cost=101448.39..101448.39 rows=4999739 width=8) (actual time=1057.065..1057.066 rows=5000000.00 loops=1)
                    Buckets: 262144  Batches: 32  Memory Usage: 8144kB
                    Buffers: shared hit=12520 read=38931, temp written=16541
                    ->  Seq Scan on product p  (cost=0.00..101448.39 rows=4999739 width=8) (actual time=0.135..470.178 rows=5000000.00 loops=1)
                          Buffers: shared hit=12520 read=38931
        ->  Hash  (cost=1637.00..1637.00 rows=100000 width=4) (actual time=15.548..15.548 rows=100000.00 loops=1)
              Buckets: 131072  Batches: 1  Memory Usage: 4540kB
              Buffers: shared hit=637
              ->  Seq Scan on category c  (cost=0.00..1637.00 rows=100000 width=4) (actual time=0.040..5.011 rows=100000.00 loops=1)
                    Buffers: shared hit=637
Planning Time: 0.140 ms
Execution Time: 23426.239 ms
```

### Optimization

Covering indexes on `order_details(product_id)` and `product(product_id)` let the aggregation and join read index data instead of scanning whole tables.

```sql
CREATE INDEX order_details_product_id_idx ON order_details (product_id) INCLUDE (unit_price, quantity);
CREATE INDEX product_prod_cat_idx ON product (product_id) INCLUDE (category_id);

VACUUM ANALYZE product;
VACUUM ANALYZE category;
VACUUM ANALYZE order_details;
```

### Plan After Optimization

The query is unchanged.

```sql
EXPLAIN ANALYZE WITH product_sales AS (
    SELECT
        product_id,
        SUM(unit_price * quantity) AS revenue
    FROM order_details
    GROUP BY product_id
)
SELECT
    c.category_id,
    SUM(ps.revenue) AS total_revenue
FROM category c
LEFT JOIN product p
    USING (category_id)
LEFT JOIN product_sales ps
    USING (product_id)
GROUP BY c.category_id;
```

```text
HashAggregate  (cost=1819562.59..1820562.59 rows=100000 width=12) (actual time=15502.289..15511.968 rows=100000.00 loops=1)
  Group Key: c.category_id
  Batches: 1  Memory Usage: 8217kB
  Buffers: shared hit=48834464 read=205877 written=1
  ->  Hash Right Join  (cost=2888.00..1795150.82 rows=4882355 width=12) (actual time=23.392..14433.515 rows=5000000.00 loops=1)
        Hash Cond: (p.category_id = c.category_id)
        Buffers: shared hit=48834464 read=205877 written=1
        ->  Merge Left Join  (cost=1.00..1724690.56 rows=4999922 width=12) (actual time=0.617..13111.147 rows=5000000.00 loops=1)
              Merge Cond: (p.product_id = order_details.product_id)
              Buffers: shared hit=48834464 read=205240 written=1
              ->  Index Only Scan using product_prod_cat_idx on product p  (cost=0.43..90082.46 rows=4999922 width=8) (actual time=0.563..472.372 rows=5000000.00 loops=1)
                    Heap Fetches: 0
                    Index Searches: 1
                    Buffers: shared hit=1 read=13665
              ->  GroupAggregate  (cost=0.56..1511088.64 rows=4934207 width=12) (actual time=0.050..11930.596 rows=5000000.00 loops=1)
                    Group Key: order_details.product_id
                    Buffers: shared hit=48834463 read=191575 written=1
                    ->  Index Only Scan using order_details_product_id_idx on order_details  (cost=0.56..961745.53 rows=50000104 width=12) (actual time=0.034..8278.591 rows=50000000.00 loops=1)
                          Heap Fetches: 0
                          Index Searches: 1
                          Buffers: shared hit=48834463 read=191575 written=1
        ->  Hash  (cost=1637.00..1637.00 rows=100000 width=4) (actual time=22.663..22.664 rows=100000.00 loops=1)
              Buckets: 131072  Batches: 1  Memory Usage: 4540kB
              Buffers: shared read=637
              ->  Seq Scan on category c  (cost=0.00..1637.00 rows=100000 width=4) (actual time=0.900..9.769 rows=100000.00 loops=1)
                    Buffers: shared read=637
Planning:
  Buffers: shared hit=39 read=4
Planning Time: 1.835 ms
Execution Time: 15514.354 ms
```

### Bottleneck and Impact

**Bottleneck:** The query groups all 50 million `order_details` rows by `product_id`. The HashAggregate spilled to disk (`Batches: 65`, `Disk Usage: 520160kB`), and the hash join against `product` also spilled (`Batches: 32`).

**How the indexes helped:** `order_details_product_id_idx` covers `product_id`, `unit_price`, and `quantity`. The aggregation can read index data already in `product_id` order, so it runs as a GroupAggregate with no hash table and no temp files. `product_prod_cat_idx` provides sorted input for the joins, so the plan changes from hash joins to a Merge Left Join. Execution time dropped from 23426.239 ms to 15514.354 ms. The query still reads all 50 million rows (the Index Only Scan takes about 8.3 s), so the remaining cost is the full aggregation itself.
