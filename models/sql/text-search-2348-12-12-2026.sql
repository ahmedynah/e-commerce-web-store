-- Add a PostgreSQL full-text search vector for name and short description.
ALTER TABLE product
ADD COLUMN text_search_vector TSVECTOR GENERATED ALWAYS AS (
    TO_TSVECTOR(
        'english',
        COALESCE(product_name, '')
        || ' '
        || COALESCE(product_short_description, '')
    )
) STORED;

CREATE INDEX text_search_idx ON product USING gin (text_search_vector);

-- Search active products using the name or short description.
SELECT product_id
FROM product
WHERE
    text_search_vector @@ PLAINTO_TSQUERY('english', :search_term)
    AND product_status = 'active';
