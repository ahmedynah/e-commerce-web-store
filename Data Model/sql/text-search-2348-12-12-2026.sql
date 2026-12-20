-- This query in MySQL adds a full-text search capability to the product table based on the product name and short description.
Alter TABLE product
ADD COLUMN text_search_vector tsvector ALWAYS GENERATED AS (
  to_tsvector(coalesce(product_name, '') || ' ' || coalesce(product_short_description, ''))
) STORED
ADD FULLTEXT INDEX text_search_idx (text_search_vector);

-- Write an SQL query to search for products using the name or description
SELECT *
FROM product
WHERE text_search_vector @@ plainto_tsquery(:search_term)
  AND product_status = 'active';

-- This query in postgresql adds a full-text search capability to the product table based on the product name and short description.
-- The 'english' configuration is used for full-text search to handle English language text appropriately.
-- This ensures that the full-text search considers English language rules for tokenization and stemming.
ALTER TABLE product
ADD COLUMN text_search_vector tsvector GENERATED ALWAYS AS (
  to_tsvector('english', coalesce(product_name, '') || ' ' || coalesce(product_short_description, ''))
) STORED;

CREATE INDEX text_search_idx ON product USING GIN (text_search_vector);

-- Write an SQL query to search for products using the name or description
SELECT *
FROM product
WHERE text_search_vector @@ plainto_tsquery('english', :search_term)
  AND product_status = 'active';