CREATE TABLE IF NOT EXISTS sale_history (
    order_id SERIAL PRIMARY KEY,
    order_date DATE NOT NULL,
    customer_id INT,
    customer_name VARCHAR(255) NOT NULL,
    customer_address VARCHAR(255),
    product_id INT NOT NULL,
    product_name VARCHAR(255) NOT NULL,
    product_quantity INT NOT NULL,
    product_price NUMERIC(10, 2) NOT NULL
);


-- Function to insert a sale history record after an order item is inserted
CREATE FUNCTION insert_sale_history_record()
RETURNS TRIGGER 
AS $$ -- Function body starts here
BEGIN
    INSERT INTO sale_history (order_date, customer_id, customer_name, customer_address, product_id, product_name, product_quantity, product_price)
    -- LEFT JOIN keeps cash orders (NULL order_customer_id); their customer_id stays NULL and the name defaults to 'Cash Customer'
    SELECT o.order_date, c.customer_id, COALESCE(c.customer_name, 'Cash Customer'), c.customer_address, p.product_id, p.product_name, oi.product_quantity, oi.product_price 
    FROM orders o
            INNER JOIN order_item oi USING (order_id)
            INNER JOIN product p USING (product_id)
            LEFT JOIN customer c ON c.customer_id = o.order_customer_id
    WHERE oi.order_item_id = NEW.order_item_id; -- Only the newly inserted item, so multi-item orders do not duplicate rows
    RETURN NEW;
END;
$$ LANGUAGE plpgsql; -- End of function definition


-- Trigger to create a sale history record after an order is inserted
CREATE OR REPLACE TRIGGER sale_history_trigger
AFTER INSERT ON order_item
FOR EACH ROW
EXECUTE FUNCTION insert_sale_history_record();

