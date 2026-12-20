-- noqa: disable=LT05
CREATE TABLE IF NOT EXISTS vendor (
    vendor_id BIGINT PRIMARY KEY,
    vendor_name TEXT NOT NULL
);

ALTER TABLE product ADD COLUMN IF NOT EXISTS vendor_id BIGINT;

-- Add vendor_id column to product table and create foreign key constraint if it doesn't exist
-- I have added the DO block to conditionally create the foreign key constraint only if it doesn't exist.
-- Without the DO block, attempting to add the foreign key constraint when it already exists would result in an error.
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_product_vendor') THEN
    ALTER TABLE product ADD CONSTRAINT fk_product_vendor FOREIGN KEY (vendor_id) REFERENCES vendor(vendor_id);
  END IF;
END $$;

-- Replace the base indexes from the create script with covering and partial versions used by the recommendations
DROP INDEX IF EXISTS idx_order_item_product_id;
CREATE INDEX idx_order_item_product_id ON order_item (product_id) INCLUDE (
    product_quantity
);

-- Change to covering and partial indexes for better performance with recommendations
DROP INDEX IF EXISTS idx_product_category_product_id;
CREATE INDEX idx_product_category_product_id ON product_category (
    product_id
) WHERE product_category_default
= TRUE;

-- Change to covering index for order_customer_id to improve query performance on customer-based recommendations
DROP INDEX IF EXISTS idx_order_customer_id;
CREATE INDEX idx_order_customer_id ON orders (order_customer_id) INCLUDE (
    order_id
);

-- Create index on product vendor_id for faster vendor-based recommendations
CREATE INDEX IF NOT EXISTS idx_product_vendor_id ON product (vendor_id);

INSERT INTO vendor (vendor_id, vendor_name)
VALUES
    (1, 'Vendor A'),
    (2, 'Vendor B'),
    (3, 'Vendor C')
ON CONFLICT (vendor_id) DO NOTHING;

-- Products priced below 10 are left without a vendor and are excluded from vendor-based recommendations.
UPDATE product
SET vendor_id = 1
WHERE vendor_id IS NULL AND product_price >= 10 AND product_price < 30;

UPDATE product
SET vendor_id = 2
WHERE vendor_id IS NULL AND product_price >= 30 AND product_price < 50;

UPDATE product
SET vendor_id = 3
WHERE vendor_id IS NULL AND product_price >= 50;

-- ============================================

-- Precomputed popularity per product and category.
-- Refresh after order imports with: REFRESH MATERIALIZED VIEW CONCURRENTLY product_popularity;
CREATE MATERIALIZED VIEW IF NOT EXISTS product_popularity AS
SELECT
    p.product_id,
    p.product_name,
    pc.category_id,
    p.vendor_id,
    SUM(oi.product_quantity) AS purchase_count
FROM order_item AS oi
INNER JOIN product AS p
    ON oi.product_id = p.product_id
INNER JOIN product_category AS pc
    ON oi.product_id = pc.product_id
WHERE
    pc.product_category_default = TRUE
    AND p.product_status = 'active'
GROUP BY p.product_id, p.product_name, pc.category_id, p.vendor_id;

CREATE UNIQUE INDEX IF NOT EXISTS idx_product_popularity_pk ON product_popularity (
    product_id, category_id
);
CREATE INDEX IF NOT EXISTS idx_product_popularity_category_rank ON product_popularity (
    category_id, vendor_id, purchase_count DESC
);

-- Recommend popular products from the categories and vendors the customer has bought from,
-- excluding products the customer has already purchased.
WITH customer_purchases AS (
    SELECT DISTINCT
        oi.product_id,
        pc.category_id,
        p.vendor_id
    FROM order_item AS oi
    INNER JOIN orders AS o ON oi.order_id = o.order_id
    INNER JOIN product AS p
        ON oi.product_id = p.product_id
    INNER JOIN product_category AS pc
        ON oi.product_id = pc.product_id
    WHERE
        o.order_customer_id = :customer_id
        AND pc.product_category_default = TRUE
        AND p.vendor_id IS NOT NULL
)

SELECT
    pp.product_id,
    pp.product_name,
    pp.category_id,
    pp.vendor_id,
    pp.purchase_count
FROM product_popularity AS pp
WHERE
    pp.category_id IN (SELECT cp.category_id FROM customer_purchases AS cp)
    AND pp.vendor_id IN (SELECT cp.vendor_id FROM customer_purchases AS cp)
    AND NOT EXISTS (
        SELECT 1
        FROM customer_purchases AS cp
        WHERE cp.product_id = pp.product_id
    )
ORDER BY pp.purchase_count DESC
LIMIT :limit;

-- ===============
-- Recommend popular products from the categories the customer has bought from,
-- excluding products the customer has already purchased.
-- name: category_recommendations
WITH customer_purchases AS (
    SELECT DISTINCT
        oi.product_id,
        pc.category_id
    FROM order_item AS oi
    INNER JOIN orders AS o ON oi.order_id = o.order_id
    INNER JOIN product_category AS pc
        ON oi.product_id = pc.product_id
    WHERE
        o.order_customer_id = :customer_id
        AND pc.product_category_default = TRUE
)

SELECT
    pp.product_id,
    pp.product_name,
    pp.category_id,
    pp.purchase_count
FROM product_popularity AS pp
WHERE
    pp.category_id IN (SELECT cp.category_id FROM customer_purchases AS cp)
    AND NOT EXISTS (
        SELECT 1
        FROM customer_purchases AS cp
        WHERE cp.product_id = pp.product_id
    )
ORDER BY pp.purchase_count DESC
LIMIT :limit;

-- CRON for refreshing the materialized view
CREATE OR REPLACE FUNCTION REFRESH_PRODUCT_POPULARITY() RETURNS VOID AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY product_popularity;
END;
$$ LANGUAGE plpgsql;

-- Example CRON job to refresh the materialized view every day at midnight
-- 0 0 * * * psql -d e-commerce -c "SELECT refresh_product_popularity();"
