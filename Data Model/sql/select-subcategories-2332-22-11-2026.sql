-- noqa: disable=LT05
CREATE TABLE IF NOT EXISTS category_subcategory (
    category_subcategory_id BIGINT PRIMARY KEY,
    category_id BIGINT NOT NULL,
    subcategory_id BIGINT NOT NULL,
    FOREIGN KEY (category_id) REFERENCES category (category_id),
    FOREIGN KEY (subcategory_id) REFERENCES category (category_id)
);

CREATE INDEX IF NOT EXISTS idx_category_subcategory_category_id ON category_subcategory (
    category_id
);
CREATE INDEX IF NOT EXISTS idx_category_subcategory_subcategory_id ON category_subcategory (
    subcategory_id
);

-- Description: Select subcategories for a given category using different approaches.
-- Adjacency list approach to select subcategories for a given category
-- Adjacency list approach to select subcategories for a given category
-- The advantage of this approach is that it is simple and works well for direct parent-child relationships.
-- The disadvantage is that it cannot handle deep hierarchies efficiently.
SELECT
    cat.category_id,
    cat.category_name,
    cat.category_description,
    cat.category_parent_id
FROM category_subcategory AS cs
INNER JOIN category AS cat
    ON cs.subcategory_id = cat.category_id
WHERE cs.category_id = :category_id;

-- Self-referencing approach to select subcategories for a given category
-- The advantage of this approach is that it directly uses the parent-child relationship within the same table, making it simpler for shallow hierarchies.
-- The disadvantage is that it cannot handle deep hierarchies efficiently.
SELECT
    child.category_id,
    child.category_name,
    child.category_description,
    child.category_parent_id
FROM category AS parent
INNER JOIN category AS child
    ON parent.category_id = child.category_parent_id
WHERE parent.category_id = :category_id;

-- Recursive CTE approach to select subcategories for all 
-- This is a better approach due to its ability to handle an arbitrary depth of subcategories
WITH RECURSIVE category_tree AS (
    SELECT
        cat.category_id,
        cat.category_name,
        1 AS "Level",
        cat.category_name::TEXT AS "Path"
    FROM category AS cat
    WHERE cat.category_parent_id IS null

    UNION ALL

    SELECT
        sub.category_id,
        sub.category_name,
        ct."Level" + 1 AS "Level",
        CONCAT(ct."Path", ' > ', sub.category_name::TEXT) AS "Path"
    FROM category AS sub
    INNER JOIN category_tree AS ct
        ON sub.category_parent_id = ct.category_id
)

SELECT
    category_id,
    category_name,
    "Level",
    "Path"
FROM category_tree
ORDER BY "Level", "Path";
