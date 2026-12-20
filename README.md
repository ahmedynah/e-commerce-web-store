# e-commerce-web-store

This repository demonstrates the design and implementation of a relational database for an e-commerce web store using PostgreSQL.

The project focuses on fundamental database concepts, including relational modeling, entity relationships, primary and foreign keys, integrity constraints, SQL queries, aggregation, reporting, denormalization, indexing, and concurrency control.

## Content

- [Introduction](#introduction)
- [Goal](#goal)
- [Project Objectives](#project-objectives)
- [Technologies](#technologies)
- [Domain](#domain)
- [Vision](#vision)
- [Features](#features)
- [Functional Requirements](#functional-requirements)
    - [Store Owner Requirements](#the-store-owner-requirements)
    - [Customer Requirements](#the-customer-requirements)
- [Non-Functional Requirements](#non-functional-requirements)
- [Constraints](#constraints)
- [Assumptions](#assumptions)
- [Database Design](#database-design)
- [ERD Diagram](#erd-diagram)
- [Reports](#reports)
- [Concurrency and Locking](#concurrency-and-locking)
- [Denormalization](#denormalization)
- [Query Performance Optimization](#query-performance-optimization)
- [Future Improvements](#future-improvements)


## Introduction

This project is an e-commerce web store designed to facilitate online shopping and tracking orders efficiently for customers and provide the store owner with a comprehensive dashboard to manage his or her products, orders, and customers. The platform aims to deliver a seamless shopping experience while ensuring efficient store management.

## Goal

The goal is to apply database design principles and SQL concepts to a realistic online store, showing how a well-structured relational database supports shopping, order tracking, and store-owner reporting while keeping data consistent.

## Project Objectives

The main objectives of this project are:

*   Design a relational database schema for an e-commerce web store.
*   Identify entities, attributes, and relationships.
*   Draw the Entity Relationship Diagram (ERD).
*   Write SQL queries for business reporting and product recommendations.
*   Apply normalization and denormalization techniques.
*   Demonstrate row and table locking for concurrent stock updates.
*   Tune queries with indexes and `EXPLAIN ANALYZE`.

## Technologies

*   **Database:** PostgreSQL (DO blocks, materialized views, PL/pgSQL triggers and functions, generated columns, and GIN full-text indexes)
*   **Language:** SQL
*   **Diagrams:** PlantUML (ER diagram source)
*   **Dashboard previews:** HTML and CSS
*   **CI:** GitHub Actions runs `sqlfluff lint` on every `.sql` file (see [workflow.yml](.github/workflows/workflow.yml))

## Dashboard previews

The dashboards are a **local-only demo**, with no authentication. Anyone on the same computer can select customers and see owner reports. Use only a demo database without sensitive data; do not expose this server through a proxy or use it for production.

1. Prepare a PostgreSQL demo database with the core schema and the `product_popularity` materialized view, as described in [Setup](#setup). Populate it with demo data. Refresh the view after importing orders.
2. Install the existing PostgreSQL driver: `pip install -r tests/requirements-test.txt`.
3. Set `DATABASE_URL` to your PostgreSQL connection string in your environment (do not commit credentials). Use a database account with read-only privileges.
4. From the repository root, run `python dashboard\app.py` and open [http://127.0.0.1:8000](http://127.0.0.1:8000). Stop it with Ctrl+C.

Do not open the dashboard HTML files directly in a browser. They are server templates: opening them as files will not load the stylesheet correctly or replace the database placeholders. Start the server and use the URL above instead.

The customer selector loads order history and category-based recommendations. Product search and the category filter query active products. The owner page runs daily revenue, monthly top-selling products, customers spending over $500 in the past month, and above-average-price category reports. Report buttons submit forms to the local server; the server uses parameterized SQL and read-only transactions. These are reporting views, not shopping or inventory management actions.

### Customer dashboard

![Customer dashboard running locally](<dashboard/customer-dashboard.png>)

### Store owner dashboard

![Store owner dashboard running locally](<dashboard/owner-dashboard.png>)

## Domain

The domain of this project is e-commerce, focusing on online retail and digital storefront management. It encompasses functionalities for both customers and store owners, including product browsing, order placement, order tracking, and administrative management of products, orders, and customer information.

## Vision

The vision of this project is to create a user-friendly and efficient e-commerce platform that enhances the online shopping experience for customers while providing store owners with powerful tools to manage their business effectively. The platform aims to streamline the shopping and management processes, ensuring customer satisfaction and operational efficiency.

## Features

The key features of this e-commerce web store include:
- To allow people to select from products, place an order, and track their order status, all from their browser.
- To allow the store owner to manage product inventory in the web store.
- To provide a reporting capability to the store owner on the success of the e-commerce venture.

## Functional Requirements

- ### The store owner requirements
    - The web store must display the products that are available, so that
    customers can see them, and thus want to purchase them.
    - Products must be searchable and organized into categories and subcategories.
    - The store owner needs private administrative pages (protected by an owner ID and password) to add, update, and remove products. Crucially, if a product has **any sales history, it cannot be hard-deleted** without corrupting historical order records. Instead, products require a **status indicator (** **active** **/** **deleted** **)** so they can be hidden from shoppers while preserving history.
    - Generate reports and answer questions :
        - Which products or categories sold the most/least.
        - Which customer types bought which products.
        - Whether special discounts were effective.
    - Because the store owner handles fulfillment directly, orders must capture products ordered, quantities, discounts, total shipping cost, taxes (if any), and total cost.

- ### The customer requirements
    - To complete a purchase, a customer only needs to provide **valid payment authorization** and **shipping details** (name and shipping address). As a rule of thumb, **all optional customer profile items should remain optional**—forcing users to fill out intrusive fields on order forms leads to abandoned orders.
    - Restrict storing personal data beyond the bare minimum without explicit consent.
    - Asking for an **e-mail address** enables shipping confirmations, while allowing customers to return and track orders requires storing a **customer ID and password**.
    - Payment data is handed off to a **third-party payment processor** (such as Authorize.Net, LinkPoint International, VeriSign Inc., PayPal, or 2CheckOut.Com), and the database simply records the returned outcome (`"payment approved"` or `"payment denied"`).

## Non-Functional Requirements
- Minimal response time for user interactions to ensure a smooth shopping experience.
- High availability to ensure the platform is accessible to users at all times.
- Scalability to handle increasing numbers of users and transactions efficiently.
- Security measures to protect sensitive customer and payment data.
- Cross-browser compatibility to provide a consistent experience across different web browsers.
- Mobile responsiveness to ensure usability on various devices, including smartphones and tablets.

## Constraints
- The database must be capable of handling product, order, and customer data efficiently.
- The system should comply with relevant data protection and privacy regulations.
- The application must be deployable on common web servers and cloud platforms.
- The platform should support integration with third-party services such as payment gateways and shipping providers.

## Assumptions
- The store owner has the necessary technical skills to manage the web store and its database.
- Customers have access to the internet and a web browser to interact with the store.
- The third-party payment processor is reliable and handles payment transactions securely.
- Shipping providers are capable of delivering orders to the specified addresses in a timely manner.
- The system will be maintained and updated regularly to ensure security and performance.

## Database Design

The schema targets PostgreSQL. The [models](<models/>) folder contains the DDL, the SQL practice scripts, and the mock CSV data.

### Entities

*   `product`: product details, price, stock on hand (`product_quantity_on_hand`), shipping cost, and `product_status` (`active` / `deleted`).
*   `vendor`: sellers that supply products (added by the popular-product script).
*   `category`: product categories, organized as a self-referencing hierarchy through `category_parent_id`.
*   `product_category`: many-to-many link between products and categories, with a default-category flag.
*   `category_subcategory`: alternative hierarchy table, kept for comparison.
*   `customer`: customer account data, with a unique email.
*   `discount`, `product_discount`, `order_discount`, `customer_discount`: discounts and their links to products, orders, and customers.
*   `orders`: order header with shipping, taxes, total cost, and date. `order_customer_id` is nullable for cash orders.
*   `order_item`: order lines with quantity, price, and date copied at purchase time.
*   `comment`: product comments written by customers.
*   `sale_history`: denormalized reporting table with no foreign keys.
*   `product_popularity`: materialized view of purchase counts per product and category.

### Relationships

*   CUSTOMER (1) → (M) ORDERS. An order can have no customer (cash order).
*   ORDERS (1) → (M) ORDER\_ITEM. An order should have at least one item; the schema does not enforce this.
*   PRODUCT (1) → (M) ORDER\_ITEM.
*   CATEGORY (M) ↔ (M) PRODUCT through PRODUCT\_CATEGORY. One category per product should be marked as default; the schema does not enforce this.
*   CATEGORY (0..1) → (M) CATEGORY through `category_parent_id`.
*   VENDOR (1) → (M) PRODUCT. A product can have no vendor.
*   CUSTOMER (M) ↔ (M) DISCOUNT through CUSTOMER\_DISCOUNT.

> ORDER\_ITEM acts as an associative entity resolving the many-to-many relationship between ORDERS and PRODUCT.

### Design Decisions

*   `NUMERIC(10,2)` is used for monetary values because it avoids floating-point rounding errors.
*   `order_item` stores `product_quantity`, `product_price`, and `order_date` at purchase time, so later price changes do not alter historical orders.
*   `orders.order_total_cost` is stored as an order-level total. It must stay consistent with its order items.
*   Products are soft-deleted (`product_status = 'deleted'`) instead of removed, so sales history is preserved.
*   `customer_password` must hold a securely hashed password, never plaintext. The mock CSV passwords are placeholders.

### Setup

**Start here**
- [models reference](<models/data-model-draft.md>): tables, columns, and business rules.
- [ER diagram](<models/e-commerce-er-diagram.puml>): PlantUML source for the schema.
- [Mock data](<models/csv_dummy_data/README.md>): CSV import notes.

**Load order** (run against an empty PostgreSQL database)
1. `models/sql/create-ecommerce-product-0203-21-11-2026.sql`: core tables, constraints, and indexes.
2. `models/sql/popular-product-recommendation-1860-05-12-2026.sql`: adds `vendor`, `product.vendor_id`, and the `product_popularity` materialized view. The final queries need `:customer_id` and `:limit` parameters.
3. `models/sql/select-subcategories-2332-22-11-2026.sql`: `category_subcategory` table and hierarchy queries, including a recursive CTE for the full category tree.

The text-search script has two blocks. The MySQL block is intentional for MySQL deployments and is skipped on PostgreSQL. The PostgreSQL block runs as written.

**Topic index**

| Topic | File |
| --- | --- |
| Schema, constraints, FK indexes | `sql/create-ecommerce-product-0203-21-11-2026.sql` |
| Covering and partial indexes | `sql/popular-product-recommendation-1860-05-12-2026.sql` |
| Materialized views and refresh | `sql/popular-product-recommendation-1860-05-12-2026.sql` |
| Recursive CTE for category trees | `sql/select-subcategories-2332-22-11-2026.sql` |
| Triggers and denormalized history | `sql/sale-history-2156-21-11-2026.sql` |
| Reporting (aggregates, HAVING, ranking) | `sql/daily-report-0204-21-11-2026.sql` |
| Row and table locks | `sql/locks-2020-18-12-2026.sql` |
| Query tuning with `EXPLAIN ANALYZE` | `sql/query-performance-optimization-practice.md` |
| Full-text search | `sql/text-search-2348-12-12-2026.sql` |

**Tests** (`tests/`): a pytest suite that builds the schema in a scratch PostgreSQL database, loads fixture data through SQL functions (`tests/sql/seed_functions.sql`), and checks the results of each query. It covers the PostgreSQL queries in the reports, recommendations, hierarchy, sale-history, and text-search scripts. The MySQL full-text block, the illustrative locks script, and the performance practice are not covered. Run it with:

```powershell
pip install -r tests/requirements-test.txt
$env:TEST_DATABASE_URL = "postgresql://user:password@localhost:5432/ecommerce_test"
python -m pytest tests
```

## ERD Diagram

The PlantUML source is [e-commerce-er-diagram.puml](<models/e-commerce-er-diagram.puml>). The preview below is the same schema written in Mermaid so GitHub can render it directly. Keep the two in sync when the schema changes.

```mermaid
erDiagram
    vendor {
        BIGINT vendor_id PK
        TEXT vendor_name
    }
    product {
        BIGINT product_id PK
        VARCHAR product_name
        VARCHAR product_short_description
        TEXT product_long_description
        VARCHAR product_size
        VARCHAR product_color
        VARCHAR product_image_url
        NUMERIC product_weight
        INT product_quantity_on_hand
        NUMERIC product_shipping_cost
        NUMERIC product_price
        VARCHAR product_status
        BIGINT vendor_id FK
    }
    category {
        BIGINT category_id PK
        VARCHAR category_name
        TEXT category_description
        BIGINT category_parent_id FK
    }
    category_subcategory {
        BIGINT category_subcategory_id PK
        BIGINT category_id FK
        BIGINT subcategory_id FK
    }
    product_category {
        BIGINT product_category_id PK
        BIGINT product_id FK
        BIGINT category_id FK
        BOOLEAN product_category_default
    }
    product_discount {
        BIGINT product_discount_id PK
        BIGINT product_id FK
        BIGINT discount_id FK
    }
    customer {
        BIGINT customer_id PK
        VARCHAR customer_name
        VARCHAR customer_email UK
        VARCHAR customer_password
        TEXT customer_address
        VARCHAR customer_phone
    }
    discount {
        BIGINT discount_id PK
        VARCHAR discount_code UK
        TEXT discount_description
        NUMERIC discount_amount
        NUMERIC discount_percentage
        DATE discount_start_date
        DATE discount_end_date
    }
    orders {
        BIGINT order_id PK
        BIGINT order_customer_id FK
        NUMERIC order_total_shipping_cost
        NUMERIC order_taxes
        NUMERIC order_total_cost
        TIMESTAMP order_date
    }
    order_item {
        BIGINT order_item_id PK
        BIGINT order_id FK
        BIGINT product_id FK
        BIGINT order_item_discount FK
        INT product_quantity
        NUMERIC product_price
        TIMESTAMP order_date
    }
    order_discount {
        BIGINT order_discount_id PK
        BIGINT order_id FK
        BIGINT discount_id FK
    }
    customer_discount {
        BIGINT customer_id PK, FK
        BIGINT discount_id PK, FK
    }
    comment {
        BIGINT comment_id PK
        BIGINT comment_product_id FK
        BIGINT comment_customer_id FK
        TEXT comment_text
        TIMESTAMP comment_date
    }
    sale_history {
        INT order_id PK
        DATE order_date
        INT customer_id
        VARCHAR customer_name
        VARCHAR customer_address
        INT product_id
        VARCHAR product_name
        INT product_quantity
        NUMERIC product_price
    }
    product_popularity {
        BIGINT product_id PK
        BIGINT category_id PK
        VARCHAR product_name
        BIGINT vendor_id
        BIGINT purchase_count
    }

    vendor |o--o{ product : supplies
    category |o--o{ category : "parent of"
    category ||--o{ category_subcategory : "category"
    category ||--o{ category_subcategory : "subcategory"
    product ||--o{ comment : receives
    customer ||--o{ comment : writes
    customer |o--o{ orders : places
    orders ||--|{ order_item : contains
    product ||--o{ order_item : ordered
    discount |o--o{ order_item : "item discount"
    product ||--|{ product_category : classified
    category ||--o{ product_category : includes
    product ||--o{ product_discount : has
    discount ||--o{ product_discount : assigned
    customer ||--o{ customer_discount : receives
    discount ||--o{ customer_discount : assigned
    orders ||--o{ order_discount : uses
    discount ||--o{ order_discount : applied
```

`sale_history` (a trigger-filled reporting table with no foreign keys) and `product_popularity` (a materialized view) have no relationship lines, as in the PlantUML source.

## Reports

Each report is a query in [daily-report-0204-21-11-2026.sql](<models/sql/daily-report-0204-21-11-2026.sql>) or [popular-product-recommendation-1860-05-12-2026.sql](<models/sql/popular-product-recommendation-1860-05-12-2026.sql>). Parameters use the `:name` syntax.

#### 1\. Daily Revenue Report

Requirement: Write an SQL query to generate a daily report of the total revenue for a specific date.

```
SELECT :start_date::date as "Day", COUNT(*) as "Order Count", SUM(ord.order_total_cost) AS "Total Revenue"
FROM orders AS ord
WHERE ord.order_date >= :start_date::timestamp and ord.order_date < :start_date::timestamp + INTERVAL '1 day';
```

#### 2\. Monthly Top-Selling Products

Requirement: Write an SQL query to generate a monthly report of the top-selling products in a given month.

```
WITH top_selling_products AS (
    SELECT oi.product_id, SUM(oi.product_quantity) AS "Quantity Sold", SUM(oi.product_quantity * oi.product_price) AS "Total Revenue"
    FROM order_item oi
    WHERE oi.order_date >= :start_date::timestamp AND oi.order_date < :start_date::timestamp + INTERVAL '1 month'
    GROUP BY oi.product_id
)
SELECT DENSE_RANK() OVER (ORDER BY tsp."Total Revenue" DESC, tsp."Quantity Sold" DESC) AS "Rank", p.product_id, p.product_name, tsp."Quantity Sold", tsp."Total Revenue"
FROM product p
INNER JOIN top_selling_products tsp
USING (product_id)
ORDER BY "Rank";
```

#### 3\. Customers with More Than $500 in Orders During the Past Month

Requirement: Write a SQL query to retrieve a list of customers who have placed orders totaling more than $500 in the past month. Include customer names and their total order amounts.

```
WITH monthly_customer_totals AS (
    SELECT o.order_customer_id, SUM(o.order_total_cost) AS total_spent
    FROM orders o
    WHERE o.order_date >= CURRENT_DATE - INTERVAL '1 month'
    GROUP BY o.order_customer_id
    HAVING SUM(o.order_total_cost) > 500
)
SELECT cst.customer_name, mct.total_spent
FROM monthly_customer_totals mct
INNER JOIN customer cst
    ON mct.order_customer_id = cst.customer_id;
```

#### 4\. Categories Whose Average Price Is Above the Overall Average

Requirement: Get all categories whose average product price is higher than the average price of all products.

```
SELECT category_name
FROM category
WHERE category_id IN (
    SELECT pc.category_id
    FROM product_category pc
    JOIN product p
    ON p.product_id = pc.product_id
    GROUP BY pc.category_id
    HAVING AVG(p.product_price) > (SELECT AVG(product_price) FROM product)
);
```

#### 5\. Popular Product Recommendations

Requirement: Suggest popular products in the same category and for the same vendor as the customer's past purchases, excluding products the customer has already bought.

The script adds a `vendor` table and `product.vendor_id`, then precomputes `product_popularity`, a materialized view. Refresh it after order imports:

```
REFRESH MATERIALIZED VIEW CONCURRENTLY product_popularity;
```

```
WITH customer_purchases AS (
    SELECT DISTINCT oi.product_id, pc.category_id, p.vendor_id
    FROM order_item oi
    JOIN orders o USING (order_id)
    JOIN product p USING (product_id)
    JOIN product_category pc USING (product_id)
    WHERE o.order_customer_id = :customer_id
      AND pc.product_category_default = TRUE
      AND p.vendor_id IS NOT NULL
)
SELECT pp.product_id, pp.product_name, pp.category_id, pp.vendor_id, pp.purchase_count
FROM product_popularity pp
WHERE pp.category_id IN (SELECT cp.category_id FROM customer_purchases cp)
  AND pp.vendor_id IN (SELECT cp.vendor_id FROM customer_purchases cp)
  AND NOT EXISTS (
      SELECT 1 FROM customer_purchases cp WHERE cp.product_id = pp.product_id
  )
ORDER BY pp.purchase_count DESC
LIMIT :limit;
```

Notes:

*   Products priced below 10 have no vendor in the sample data, so they are excluded from vendor-based recommendations.
*   The script also includes a category-only variant, which drops the vendor condition.
*   The query and index design are described in [query-performance-optimization-practice.md](<models/sql/query-performance-optimization-practice.md>).

## Concurrency and Locking

PostgreSQL locks whole rows, not individual columns, so `stock_quantity` cannot be locked on its own. The examples below use the current `product` table. The [locks script](<models/sql/locks-2020-18-12-2026.sql>) is illustrative.

### 1\. Lock a Specific Product Row

```
BEGIN;

SELECT product_id, product_quantity_on_hand
FROM product
WHERE product_id = :product_id
FOR UPDATE;

UPDATE product
SET product_quantity_on_hand = product_quantity_on_hand - 1
WHERE product_id = :product_id
  AND product_quantity_on_hand > 0;

COMMIT;
```

*   `FOR UPDATE` acquires an exclusive row-level lock.
*   Other transactions that update or delete this row wait until the transaction finishes. Plain reads still succeed.
*   The lock is released on `COMMIT` or `ROLLBACK`.

### 2\. Table-Level Lock Modes

| Lock mode | Blocks | Typical use |
| --- | --- | --- |
| `LOCK TABLE product IN SHARE MODE` | INSERT, UPDATE, DELETE | Consistent reads while other readers continue |
| `LOCK TABLE product IN EXCLUSIVE MODE` | Writes and share locks; plain SELECT still runs | Bulk updates |
| `LOCK TABLE product IN ACCESS EXCLUSIVE MODE` | Everything, including SELECT | Schema changes only |

### 3\. Workaround: Lock Inventory Independently

If stock updates must not wait on edits to other product fields, move inventory into its own table:

```
CREATE TABLE product_inventory (
    product_id BIGINT PRIMARY KEY
        REFERENCES product(product_id),
    stock_quantity INTEGER NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0)
);
```

Transaction A locks the inventory row, while Transaction B updates `product` and proceeds. Transaction C, which updates `product_inventory` for the same product, waits for Transaction A to commit.

| Requirement | Solution |
| --- | --- |
| Lock only one column directly | Not supported by PostgreSQL |
| Lock an entire product row | `SELECT ... FOR UPDATE` |
| Lock inventory independently | Separate `product_inventory` table |
| Update product details while inventory is locked | Store product details and inventory in separate tables |
| Release the lock | `COMMIT` or `ROLLBACK` |

## Denormalization

Denormalization combines or duplicates data across tables to simplify queries and improve read performance, at the cost of keeping the copies consistent.

This project denormalizes in four places:

*   **`order_item` snapshots:** `product_quantity`, `product_price`, and `order_date` are copied at purchase time, so historical orders stay correct when prices change.
*   **`orders.order_total_cost`:** stores the order total instead of summing items on every read.
*   **`sale_history`:** a reporting table with customer and product names copied in. A trigger writes one row per `order_item` insert.
*   **`product_popularity`:** a materialized view that precomputes purchase counts. It must be refreshed after new orders.

Benefits:

*   Fewer JOIN operations in reports.
*   Simpler and faster summary queries.

Disadvantages:

*   Some data is stored more than once.
*   Copies must be updated or refreshed whenever the source data changes.

## Query Performance Optimization

The full walkthrough, with `EXPLAIN ANALYZE` plans and bottleneck analysis for each query, is in [query-performance-optimization-practice.md](<models/sql/query-performance-optimization-practice.md>). The matrix below summarizes the results. Timings are PostgreSQL `Execution Time` values from a Docker instance and will vary by dataset and environment.

| Query | SQL before optimization | Execution time before optimization | Optimization query | Rewrite query | SQL after optimization | Execution time after optimization |
|---|---|---|---|---|---|---|
| Total number of products in each category | `EXPLAIN ANALYZE SELECT category_id, COUNT(*) AS total_products FROM products GROUP BY category_id;` | 549.318 ms | `CREATE INDEX category_id_idx ON product(category_id);` | None (same query) | `EXPLAIN ANALYZE SELECT category_id, COUNT(*) AS total_products FROM products GROUP BY category_id;` | 201.859 ms |
| Top 10 customers by total spending | `EXPLAIN ANALYZE SELECT o.customer_id, SUM(total_amount) AS total_spending FROM orders o GROUP BY o.customer_id ORDER BY SUM(total_amount) DESC LIMIT 10;` | 10216.274 ms | `CREATE INDEX customer_id_total_amount_idx ON orders(customer_id) INCLUDE (total_amount);` | None (same query) | `EXPLAIN ANALYZE SELECT o.customer_id, SUM(total_amount) AS total_spending FROM orders o GROUP BY o.customer_id ORDER BY SUM(total_amount) DESC LIMIT 10;` | 5237.413 ms |
| Top 10 customers by total spending (materialized view) | `EXPLAIN ANALYZE SELECT o.customer_id, SUM(total_amount) AS total_spending FROM orders o GROUP BY o.customer_id ORDER BY SUM(total_amount) DESC LIMIT 10;` | 5237.413 ms (index step above) | `CREATE MATERIALIZED VIEW top_customers_mv AS SELECT customer_id, count(*), SUM(total_amount) AS total_spending FROM orders GROUP BY customer_id order by count(*) desc;` + `CREATE INDEX idx_top_customers_spending ON top_customers_mv(total_spending DESC);` | `SELECT customer_id, total_spending FROM top_customers_mv ORDER BY total_spending DESC LIMIT 10;` | `EXPLAIN ANALYZE SELECT customer_id, total_spending FROM top_customers_mv ORDER BY total_spending DESC LIMIT 10;` | 0.104 ms |
| 1000 most recent orders with customer information | `SELECT o.order_id, o.total_amount, o.order_date, c.first_name, c.last_name, c.email FROM orders o JOIN customer c USING (customer_id) ORDER BY o.order_date DESC LIMIT 1000;` | 5315.124 ms | `CREATE INDEX orders_order_date_desc_idx ON orders (order_date DESC) INCLUDE (customer_id, order_id, total_amount);` + `CREATE INDEX customer_id_covering_idx ON customer (customer_id) INCLUDE (first_name, last_name, email);` | Concatenates first and last name into one column | `EXPLAIN ANALYZE SELECT o.order_id, o.total_amount, o.order_date, c.first_name \|\| ' ' \|\| c.last_name, c.email FROM orders o JOIN customer c USING (customer_id) ORDER BY o.order_date DESC LIMIT 1000;` | 2.189 ms |
| Products with stock quantity below 10 | `EXPLAIN ANALYZE SELECT product_id, stock_quantity FROM product p WHERE p.stock_quantity < 10;` | 367.788 ms | `CREATE INDEX product_stock_quantity_idx ON product (stock_quantity) INCLUDE (product_id);` | None (same query) | `EXPLAIN ANALYZE SELECT product_id, stock_quantity FROM product p WHERE p.stock_quantity < 10;` | 13.250 ms |
| Revenue generated from each product category | `EXPLAIN ANALYZE WITH product_sales AS ( SELECT product_id, SUM(unit_price * quantity) AS revenue FROM order_details GROUP BY product_id ) SELECT c.category_id, SUM(ps.revenue) AS total_revenue FROM category c LEFT JOIN product p USING (category_id) LEFT JOIN product_sales ps USING (product_id) GROUP BY c.category_id;` | 23426.239 ms | `CREATE INDEX order_details_product_id_idx ON order_details (product_id) INCLUDE (unit_price, quantity);` + `CREATE INDEX product_prod_cat_idx ON product (product_id) INCLUDE (category_id);` | None (same query) | `EXPLAIN ANALYZE WITH product_sales AS ( SELECT product_id, SUM(unit_price * quantity) AS revenue FROM order_details GROUP BY product_id ) SELECT c.category_id, SUM(ps.revenue) AS total_revenue FROM category c LEFT JOIN product p USING (category_id) LEFT JOIN product_sales ps USING (product_id) GROUP BY c.category_id;` | 15514.354 ms |

> The "SQL" columns show each query on one line so it fits in a table cell. The formatted, multi-line versions are in the practice file.
>
> The "1000 most recent orders" rewrite changes the output shape: the name columns are combined into one column.


The query names and tables in this matrix (`products`, `order_details`, `stock_quantity`) come from the practice scripts and do not match the current schema; see [Future Improvements](#future-improvements).

## Future Improvements

*   **Production dashboards:** add authentication, authorization, and a production web server before using real customer data.
*   **Different table names:** the [query-performance practice](<models/sql/query-performance-optimization-practice.md>) uses names such as `products` and `order_details`. The current names are `product`, `orders`, and `order_item`.