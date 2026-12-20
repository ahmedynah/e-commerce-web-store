-- noqa: disable=RF05
-- name: daily_sales
SELECT
    :start_date::date AS "Day",
    COUNT(*) AS "Order Count",
    SUM(ord.order_total_cost) AS "Total Revenue"
FROM orders AS ord
WHERE
    ord.order_date >= :start_date::timestamp
    AND ord.order_date < :start_date::timestamp + interval '1 day';

-- ==============================================

-- Description: generate a monthly top-selling product report.
SELECT -- noqa: ST06
    DENSE_RANK() OVER (
        ORDER BY
            SUM(oi.product_quantity * oi.product_price) DESC,
            SUM(oi.product_quantity) DESC
    ) AS "Rank",
    prod.product_name,
    SUM(oi.product_quantity) AS "Quantity Sold",
    SUM(oi.product_quantity * oi.product_price) AS "Total Revenue"
FROM product AS prod
INNER JOIN order_item AS oi
    ON prod.product_id = oi.product_id
WHERE
    oi.order_date >= :start_date::timestamp
    AND oi.order_date < :start_date::timestamp + interval '1 month'
GROUP BY prod.product_id, prod.product_name
ORDER BY "Rank";

-- CTE approach to calculate monthly totals first.
-- name: monthly_top_products
WITH top_selling_products AS (
    SELECT
        oi.product_id,
        SUM(oi.product_quantity) AS "Quantity Sold",
        SUM(oi.product_quantity * oi.product_price) AS "Total Revenue"
    FROM order_item AS oi
    WHERE
        oi.order_date >= :start_date::timestamp
        AND oi.order_date < :start_date::timestamp + interval '1 month'
    GROUP BY oi.product_id
)

SELECT -- noqa: ST06
    DENSE_RANK() OVER (
        ORDER BY
            tsp."Total Revenue" DESC,
            tsp."Quantity Sold" DESC
    ) AS "Rank",
    p.product_id,
    p.product_name,
    tsp."Quantity Sold",
    tsp."Total Revenue"
FROM product AS p
INNER JOIN top_selling_products AS tsp
    ON p.product_id = tsp.product_id
ORDER BY "Rank";

-- ==============================================

-- Description: find customers with monthly totals above $500.
SELECT
    cst.customer_name,
    ord.total_spent
FROM (
    SELECT
        o.order_customer_id,
        SUM(o.order_total_cost) AS total_spent
    FROM orders AS o
    WHERE o.order_date >= CURRENT_DATE - interval '1 month'
    GROUP BY o.order_customer_id
    HAVING SUM(o.order_total_cost) > 500
) AS ord
INNER JOIN customer AS cst
    ON ord.order_customer_id = cst.customer_id;

-- CTE approach for monthly customer totals.
-- name: monthly_customer_totals
WITH monthly_customer_totals AS (
    SELECT
        o.order_customer_id,
        SUM(o.order_total_cost) AS total_spent
    FROM orders AS o
    WHERE o.order_date >= CURRENT_DATE - interval '1 month'
    GROUP BY o.order_customer_id
    HAVING SUM(o.order_total_cost) > 500
)

SELECT
    cst.customer_name,
    mct.total_spent
FROM monthly_customer_totals AS mct
INNER JOIN customer AS cst
    ON mct.order_customer_id = cst.customer_id;

-- Denormalized sale history report.
SELECT
    sh.customer_name,
    SUM(sh.product_quantity) AS "Quantity Sold",
    SUM(sh.product_quantity * sh.product_price) AS "Total Revenue",
    CURRENT_DATE AS "Report Date"
FROM sale_history AS sh
WHERE
    sh.order_date >= (CURRENT_DATE - interval '1 month')::date
    AND sh.order_date < CURRENT_DATE
GROUP BY sh.customer_id, sh.customer_name
HAVING SUM(sh.product_quantity * sh.product_price) > 500;

-- ==============================================

-- Description: count orders and spending for named and cash customers.
SELECT
    cst.customer_name,
    COUNT(*) AS order_count,
    SUM(ord.order_total_cost) AS total_spent
FROM orders AS ord
INNER JOIN customer AS cst
    ON ord.order_customer_id = cst.customer_id
WHERE ord.order_date >= CURRENT_DATE - interval '1 month'
GROUP BY cst.customer_name, ord.order_customer_id

UNION ALL

SELECT
    'Cash Customer' AS customer_name,
    COUNT(*) AS order_count,
    SUM(ord.order_total_cost) AS total_spent
FROM orders AS ord
WHERE
    ord.order_customer_id IS NULL
    AND ord.order_date >= CURRENT_DATE - interval '1 month';

-- Single-pass LEFT JOIN report.
SELECT
    COALESCE(cst.customer_name, 'Cash Customer') AS customer_name,
    COUNT(*) AS order_count,
    SUM(ord.order_total_cost) AS total_spent
FROM orders AS ord
LEFT JOIN customer AS cst
    ON ord.order_customer_id = cst.customer_id
WHERE ord.order_date >= CURRENT_DATE - interval '1 month'
GROUP BY cst.customer_name, ord.order_customer_id
ORDER BY total_spent DESC;

-- ==============================================

-- Description: get categories above the overall average product price.
-- name: categories_above_average_price
SELECT category_name
FROM category
WHERE category_id IN (
    SELECT pc.category_id
    FROM product_category AS pc
    INNER JOIN product AS p
        ON pc.product_id = p.product_id
    GROUP BY pc.category_id
    HAVING
        AVG(p.product_price)
        > (SELECT AVG(p2.product_price) FROM product AS p2)
);

-- ==============================================

-- Description: get products above their category average price.
WITH category_avg AS (
    SELECT
        pc.category_id,
        AVG(p.product_price) AS avg_price
    FROM product_category AS pc
    INNER JOIN product AS p
        ON pc.product_id = p.product_id
    GROUP BY pc.category_id
)

SELECT
    p.product_id,
    p.product_price
FROM product AS p
WHERE EXISTS (
    SELECT 1
    FROM product_category AS pc
    INNER JOIN category_avg AS ca
        ON pc.category_id = ca.category_id
    WHERE
        pc.product_id = p.product_id
        AND p.product_price > ca.avg_price
);
