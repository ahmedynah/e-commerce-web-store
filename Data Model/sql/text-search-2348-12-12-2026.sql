Alter TABLE product
ADD COLUMN text_search_vector tsvector ALWAYS GENERATED AS (
  to_tsvector(coalesce(name, '') || ' ' || coalesce(description, ''))
) STORED
ADD FULLTEXT INDEX text_search_idx (text_search_vector);

-- Write an SQL query to search for products using the name or description
SELECT *
FROM product
WHERE text_search_vector @@ plainto_tsquery(:search_term);