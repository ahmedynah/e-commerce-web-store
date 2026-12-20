# Data Model Reference

Current PostgreSQL schema, using physical table names. Source of truth: the [sql scripts](sql/) and the [ER diagram](e-commerce-er-diagram.puml). Columns marked *(nullable)* allow `NULL`. Everything else is `NOT NULL` unless noted.

## Tables

**product**
- product_id (PK)
- product_name, product_short_description, product_long_description
- product_size, product_color, product_image_url, product_weight
- product_quantity_on_hand (CHECK >= 0)
- product_shipping_cost (CHECK >= 0)
- product_price
- product_status (`active` / `deleted`)
- vendor_id (FK → vendor) *(nullable; added by the popular-product script)*

**vendor**
- vendor_id (PK)
- vendor_name

**category**
- category_id (PK)
- category_name, category_description
- category_parent_id (FK → category) *(nullable; NULL = root)*. Adjacency list for the hierarchy.

**category_subcategory** *(alternative hierarchy approach, for comparison)*
- category_subcategory_id (PK)
- category_id (FK → category)
- subcategory_id (FK → category)

**product_category**
- product_category_id (PK)
- product_id (FK → product)
- category_id (FK → category)
- product_category_default (BOOLEAN, default FALSE). Marks the primary category. Recommendations use this flag.

**product_discount**
- product_discount_id (PK)
- product_id (FK → product)
- discount_id (FK → discount)

**customer**
- customer_id (PK)
- customer_name
- customer_email (UNIQUE)
- customer_password
- customer_address *(nullable)*
- customer_phone *(nullable)*

**discount**
- discount_id (PK)
- discount_code (UNIQUE)
- discount_description *(nullable)*
- discount_amount (CHECK >= 0) *(nullable)*
- discount_percentage (CHECK 0–100) *(nullable)*
- discount_start_date, discount_end_date

**orders**
- order_id (PK)
- order_customer_id (FK → customer) *(nullable; NULL = cash or guest order)*
- order_total_shipping_cost (CHECK >= 0)
- order_taxes (CHECK >= 0) *(nullable)*
- order_total_cost (CHECK >= 0)
- order_date (default CURRENT_TIMESTAMP)

**order_item**
- order_item_id (PK)
- order_id (FK → orders)
- product_id (FK → product)
- order_item_discount (FK → discount) *(nullable)*
- product_quantity (CHECK >= 0). Denormalized: copied at order time.
- product_price (CHECK >= 0). Denormalized: copied at order time.
- order_date (default CURRENT_TIMESTAMP). Denormalized: copied at order time.

**order_discount**
- order_discount_id (PK)
- order_id (FK → orders)
- discount_id (FK → discount)

**customer_discount**
- PK (customer_id, discount_id)
- customer_id (FK → customer)
- discount_id (FK → discount)

**comment**
- comment_id (PK)
- comment_product_id (FK → product)
- comment_customer_id (FK → customer)
- comment_text
- comment_date (default CURRENT_TIMESTAMP)

**sale_history** *(denormalized reporting table, no foreign keys)*
- order_id (SERIAL PK; this is a row id, not the order id)
- order_date
- customer_id *(nullable; NULL = cash order)*, customer_name (`'Cash Customer'` for cash orders), customer_address *(nullable)*
- product_id, product_name, product_quantity, product_price

**product_popularity** *(materialized view, not a table)*
- product_id, category_id (unique index on both)
- product_name, vendor_id, purchase_count
- Refresh with `REFRESH MATERIALIZED VIEW CONCURRENTLY product_popularity;` or `SELECT refresh_product_popularity();`

## Relationships and Rules

- A product must belong to one or more categories (`product_category`). Exactly one should have `product_category_default = TRUE`. The schema does not enforce this.
- A product has zero or one vendor, and a vendor has zero or more products.
- A product can have zero or more comments, order items, and discounts (`product_discount`).
- A category has zero or one parent and zero or more children.
- A comment must have one customer and one product.
- A customer can have zero or more orders. An order can have no customer (`order_customer_id` is NULL).
- An order must have at least one product (`order_item`). The schema does not enforce this.
- An order can have zero or more order-level discounts (`order_discount`). An order item can have zero or one item-level discount.
- Customers and discounts are many-to-many (`customer_discount`).
- Product comments and order items keep history. Products are soft-deleted with `product_status = 'deleted'` instead of being removed.

## Known Issues

Found by running the scripts against a scratch PostgreSQL 16 database.

- **sale-history script:** the function body opens with `AS $$ -- $$ to enclose...`. The `$$` inside the comment closes the dollar-quoted body early, so the function and trigger are never created.
- **sale-history script (by reading the code, not yet run):** the trigger now uses `LEFT JOIN customer` so cash orders are kept, with `customer_id` NULL and `customer_name` set to `'Cash Customer'`. The trigger selects every item of the order on each insert, so an order with N items writes duplicate rows. It should filter on the inserted `order_item_id` instead.
- **select-subcategories script:** the first query has a stray `;` before its `WHERE` clause, which is a syntax error.
- **text-search script:** it uses MySQL syntax (`ADD FULLTEXT INDEX`) and columns that do not exist (`name`, `description`). It cannot run on PostgreSQL.
- **locks and query-performance scripts:** they use older names (`products`, `quantity`, `order_details`, `total_amount`). Treat them as illustrative.
- **csv_dummy_data/README.md:** the `\copy` table names (`"Order"`, `orderitem`, `productcategory`, `orderdiscount`, `customerdiscount`) do not match the current table names (`orders`, `order_item`, `product_category`, `order_discount`, `customer_discount`).
