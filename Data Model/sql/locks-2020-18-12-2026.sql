-- Lock the entire row for product id :product_id from being updated
BEGIN
    SELECT *
    FROM product
    WHERE product_id = :product_id
    FOR UPDATE;

    -- Do some processing here while the row is locked
    UPDATE product
    SET product_quantity_on_hand = product_quantity_on_hand - 1
    WHERE product_id = :product_id;
END;

-- Lock product table while performing updates and allow no other transactions to modify it
-- This will allow concurrent transactions to read the table but prevent any other transaction from writing to it
-- Allowed concurrent operations are:
-- SELECT queries can still be executed concurrently
-- INSERT, UPDATE, DELETE queries will be blocked until the lock is released
-- No other locks can be acquired on the table until the exclusive lock is released, only this transaction can modify it.
BEGIN
    LOCK TABLE product IN EXCLUSIVE MODE;

    -- Do some processing here while the table is locked
    UPDATE product
    SET product_quantity_on_hand = product_quantity_on_hand - 1
    WHERE product_id = :product_id;
END;

-- Lock the product table in SHARE MODE to allow concurrent reads but prevent writes
-- Allowed concurrent operations are:
-- SELECT queries can still be executed concurrently
-- INSERT, UPDATE, DELETE queries will be blocked until the lock is released
-- Other locks can be acquired on the table concurrently as long as they are compatible with the SHARE MODE lock.
-- Allowed lock types with this lock:
-- SHARE MODE locks can be acquired concurrently by multiple transactions as long as they are compatible with each other.
-- Exclusive locks are not compatible with SHARE MODE locks and will be blocked until all SHARE MODE locks are released.
BEGIN
    LOCK TABLE product IN SHARE MODE;

    -- Do some processing here while the table is locked
    SELECT *
    FROM product
    WHERE product_id = :product_id;
END;


-- ACCESS EXCLUSIVE LOCKS prevents all locks, and all kinds of operations even reads.
BEGIN
    LOCK TABLE product IN ACCESS EXCLUSIVE MODE;

    -- Do some processing here while the table is locked
    UPDATE product
    SET product_quantity_on_hand = product_quantity_on_hand - 1
    WHERE product_id = :product_id;
END;
