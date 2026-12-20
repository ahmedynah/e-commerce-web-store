-- Test fixtures for the e-commerce schema, inserted through SQL functions.
-- Fixed June/July 2025 dates feed the report tests.
-- CURRENT_DATE offsets feed the "past month" tests.

CREATE OR REPLACE FUNCTION add_test_order(
    p_order_id BIGINT,
    p_customer_id BIGINT,
    p_order_date TIMESTAMP,
    p_total_shipping_cost NUMERIC,
    p_total_cost NUMERIC
)
RETURNS VOID AS $$
BEGIN
    INSERT INTO orders (
        order_id, order_customer_id, order_total_shipping_cost,
        order_taxes, order_total_cost, order_date
    )
    VALUES (p_order_id, p_customer_id, p_total_shipping_cost, 0, p_total_cost, p_order_date);
END;
$$ LANGUAGE plpgsql;

-- Copies the order date from the parent order (denormalized column).
CREATE OR REPLACE FUNCTION add_test_order_item(
    p_order_item_id BIGINT,
    p_order_id BIGINT,
    p_product_id BIGINT,
    p_quantity INT,
    p_price NUMERIC
)
RETURNS VOID AS $$
BEGIN
    INSERT INTO order_item (
        order_item_id, order_id, product_id, product_quantity, product_price, order_date
    )
    VALUES (
        p_order_item_id,
        p_order_id,
        p_product_id,
        p_quantity,
        p_price,
        (SELECT o.order_date FROM orders o WHERE o.order_id = p_order_id)
    );
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION seed_test_categories()
RETURNS VOID AS $$
BEGIN
    INSERT INTO category (category_id, category_name, category_description, category_parent_id)
    VALUES
        (1, 'Clothing', NULL, NULL),
        (2, 'Men''s Clothing', NULL, 1),
        (3, 'Women''s Clothing', NULL, 1),
        (4, 'Shoes', NULL, NULL),
        (5, 'Running Shoes', NULL, 4),
        (6, 'Electronics', NULL, NULL);

    INSERT INTO category_subcategory (category_subcategory_id, category_id, subcategory_id)
    VALUES
        (1, 1, 2),
        (2, 1, 3),
        (3, 4, 5);
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION seed_test_customers()
RETURNS VOID AS $$
BEGIN
    INSERT INTO customer (
        customer_id, customer_name, customer_email,
        customer_password, customer_address, customer_phone
    )
    VALUES
        (1, 'Alice Smith', 'alice@example.com', 'test-hash', '1 Main St', NULL),
        (2, 'Bob Jones', 'bob@example.com', 'test-hash', '2 Oak Ave', NULL),
        (3, 'Carol White', 'carol@example.com', 'test-hash', NULL, NULL),
        (4, 'Dan Brown', 'dan@example.com', 'test-hash', NULL, NULL);
END;
$$ LANGUAGE plpgsql;

-- Product 7 is soft-deleted but has sales history, so it stays in reports
-- and out of recommendations.
-- Product 5 has no vendor (price below 10), so it is excluded from
-- vendor-based recommendations.
CREATE OR REPLACE FUNCTION seed_test_products()
RETURNS VOID AS $$
BEGIN
    INSERT INTO product (
        product_id, product_name, product_short_description, product_long_description,
        product_quantity_on_hand, product_shipping_cost, product_price, product_status, vendor_id
    )
    VALUES
        (1, 'Classic Cotton T-Shirt', 'Soft everyday tee in breathable cotton', 'Test product', 100, 0, 20.00, 'active', 1),
        (2, 'Slim Fit Chinos', 'Tailored chinos for work and weekends', 'Test product', 100, 0, 45.00, 'active', 2),
        (3, 'Summer Dress', 'Light floral dress for warm days', 'Test product', 100, 0, 60.00, 'active', 3),
        (4, 'Trail Running Shoes', 'Grippy shoes for rocky trails', 'Test product', 100, 0, 80.00, 'active', 3),
        (5, 'Running Socks', 'Cushioned socks for long runs', 'Test product', 100, 0, 8.00, 'active', NULL),
        (6, 'Wireless Headphones', 'Over-ear headphones with noise cancelling', 'Test product', 100, 0, 120.00, 'active', 3),
        (7, 'Old Sneakers', 'Worn-in sneakers for casual days', 'Test product', 100, 0, 35.00, 'deleted', 2),
        (8, 'Wool Sweater', 'Warm wool sweater for winter', 'Test product', 100, 0, 55.00, 'active', 3),
        (9, 'Leather Belt', 'Genuine leather belt with brass buckle', 'Test product', 100, 0, 25.00, 'active', 1),
        (10, 'Running Jacket', 'Windproof jacket for morning runs', 'Test product', 100, 0, 90.00, 'active', 3),
        (11, 'Bluetooth Speaker', 'Portable speaker with deep bass', 'Test product', 100, 0, 40.00, 'active', 2);

    -- Product 8 has a default category (2) and a secondary category (3).
    INSERT INTO product_category (product_category_id, product_id, category_id, product_category_default)
    VALUES
        (1, 1, 2, TRUE),
        (2, 2, 2, TRUE),
        (3, 3, 3, TRUE),
        (4, 4, 5, TRUE),
        (5, 5, 5, TRUE),
        (6, 6, 6, TRUE),
        (7, 7, 5, TRUE),
        (8, 8, 2, TRUE),
        (9, 8, 3, FALSE),
        (10, 9, 2, TRUE),
        (11, 10, 5, TRUE),
        (12, 11, 6, TRUE);
END;
$$ LANGUAGE plpgsql;

-- Orders 3, 10 and 14 are cash orders (no customer).
-- Order 11 is older than one month.
CREATE OR REPLACE FUNCTION seed_test_orders()
RETURNS VOID AS $$
BEGIN
    PERFORM add_test_order(1, 1, TIMESTAMP '2025-06-10 09:00', 5, 90);
    PERFORM add_test_order(2, 2, TIMESTAMP '2025-06-10 14:00', 10, 90);
    PERFORM add_test_order(3, NULL, TIMESTAMP '2025-06-10 16:00', 0, 32);
    PERFORM add_test_order(4, 1, TIMESTAMP '2025-06-15 11:00', 0, 120);
    PERFORM add_test_order(5, 2, TIMESTAMP '2025-07-02 12:00', 0, 120);
    PERFORM add_test_order(6, 1, TIMESTAMP '2025-07-03 15:00', 0, 75);
    PERFORM add_test_order(7, 1, CURRENT_DATE - 5, 0, 300);
    PERFORM add_test_order(8, 1, CURRENT_DATE - 5, 0, 255);
    PERFORM add_test_order(9, 2, CURRENT_DATE - 5, 0, 400);
    PERFORM add_test_order(10, NULL, CURRENT_DATE - 5, 0, 600);
    PERFORM add_test_order(11, 2, CURRENT_DATE - 60, 0, 900);
    PERFORM add_test_order(12, 3, TIMESTAMP '2025-06-20 12:00', 0, 90);
    PERFORM add_test_order(13, 2, TIMESTAMP '2025-06-25 12:00', 0, 270);
    PERFORM add_test_order(14, NULL, TIMESTAMP '2025-06-27 12:00', 0, 35);

    PERFORM add_test_order_item(1, 1, 1, 2, 20);
    PERFORM add_test_order_item(2, 1, 2, 1, 45);
    PERFORM add_test_order_item(3, 2, 4, 1, 80);
    PERFORM add_test_order_item(4, 3, 5, 4, 8);
    PERFORM add_test_order_item(5, 4, 6, 1, 120);
    PERFORM add_test_order_item(6, 5, 3, 2, 60);
    PERFORM add_test_order_item(7, 6, 8, 1, 55);
    PERFORM add_test_order_item(8, 6, 1, 1, 20);
    PERFORM add_test_order_item(9, 7, 3, 5, 60);
    PERFORM add_test_order_item(10, 8, 6, 1, 120);
    PERFORM add_test_order_item(11, 8, 4, 1, 80);
    PERFORM add_test_order_item(12, 8, 8, 1, 55);
    PERFORM add_test_order_item(13, 9, 4, 5, 80);
    PERFORM add_test_order_item(14, 10, 6, 5, 120);
    PERFORM add_test_order_item(15, 11, 3, 15, 60);
    PERFORM add_test_order_item(16, 12, 9, 2, 25);
    PERFORM add_test_order_item(17, 12, 11, 1, 40);
    PERFORM add_test_order_item(18, 13, 10, 3, 90);
    PERFORM add_test_order_item(19, 14, 7, 1, 35);
END;
$$ LANGUAGE plpgsql;

-- Loads every fixture, then fills product_popularity (empty until refreshed).
CREATE OR REPLACE FUNCTION seed_test_data()
RETURNS VOID AS $$
BEGIN
    PERFORM seed_test_categories();
    PERFORM seed_test_customers();
    PERFORM seed_test_products();
    PERFORM seed_test_orders();
    REFRESH MATERIALIZED VIEW product_popularity;
END;
$$ LANGUAGE plpgsql;
