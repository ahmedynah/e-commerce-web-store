CREATE TABLE IF NOT EXISTS category_subcategory (
  category_subcategory_id BIGINT PRIMARY KEY,
  category_id BIGINT NOT NULL,
  subcategory_id BIGINT NOT NULL,
  FOREIGN KEY (category_id) REFERENCES category(category_id),
  FOREIGN KEY (subcategory_id) REFERENCES category(category_id)
);

CREATE INDEX IF NOT EXISTS idx_category_subcategory_category_id ON category_subcategory(category_id);
CREATE INDEX IF NOT EXISTS idx_category_subcategory_subcategory_id ON category_subcategory(subcategory_id);

-- Description: Select subcategories for a given category using different approaches.
-- Adjacency list approach to select subcategories for a given category
-- Adjacency list approach to select subcategories for a given category
-- The advantage of this approach is that it is simple and works well for direct parent-child relationships.
-- The disadvantage is that it cannot handle deep hierarchies efficiently.
SELECT cat.*
FROM category_subcategory cs
INNER JOIN category cat
    ON cs.subcategory_id = cat.category_id
WHERE cs.category_id = :category_id;

-- Self-referencing approach to select subcategories for a given category
-- The advantage of this approach is that it directly uses the parent-child relationship within the same table, making it simpler for shallow hierarchies.
-- The disadvantage is that it cannot handle deep hierarchies efficiently.
SELECT child.*
FROM category parent
Inner join category child
ON parent.category_id = child.category_parent_id
WHERE parent.category_id = :category_id;

-- Recursive CTE approach to select subcategories for all 
-- This is a better approach due to its ability to handle an arbitrary depth of subcategories
WITH RECURSIVE category_tree AS (
    SELECT cat.category_id, cat.category_name, 1 as "Level", cat.category_name::TEXT as "Path" 
    FROM category cat
    WHERE cat.category_parent_id is null
    
    UNION ALL

    SELECT sub.category_id, sub.category_name, ct."Level" + 1, CONCAT(ct."Path", ' > ', sub.category_name :: TEXT) 
    FROM category sub
    INNER JOIN category_tree ct
    on ct.category_id = sub.category_parent_id
)
SELECT * FROM category_tree order by "Level", "Path";