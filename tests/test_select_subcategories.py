import pytest

from sql_helpers import query

SCRIPT = "select-subcategories-2332-22-11-2026.sql"

# Category 1 has children 2 and 3, category 4 has child 5, category 6 has none.
ADJACENCY_MARKER = "FROM category_subcategory AS cs"
SELF_REFERENCE_MARKER = "FROM category AS parent"


@pytest.mark.parametrize(
    "category_id, expected",
    [
        (1, [(2, "Men's Clothing"), (3, "Women's Clothing")]),
        (4, [(5, "Running Shoes")]),
        (6, []),
    ],
)
def test_direct_subcategories_via_link_table(db, category_id, expected):
    rows = query(db, SCRIPT, ADJACENCY_MARKER, {"category_id": category_id})

    assert sorted((row[0], row[1]) for row in rows) == expected


def test_direct_subcategories_via_self_reference(db):
    rows = query(db, SCRIPT, SELF_REFERENCE_MARKER, {"category_id": 1})

    assert sorted((row[0], row[1]) for row in rows) == [(2, "Men's Clothing"), (3, "Women's Clothing")]


def test_recursive_tree_lists_every_category_by_level_and_path(db):
    rows = query(db, SCRIPT, "WITH RECURSIVE category_tree")

    assert rows == [
        (1, "Clothing", 1, "Clothing"),
        (6, "Electronics", 1, "Electronics"),
        (4, "Shoes", 1, "Shoes"),
        (2, "Men's Clothing", 2, "Clothing > Men's Clothing"),
        (3, "Women's Clothing", 2, "Clothing > Women's Clothing"),
        (5, "Running Shoes", 2, "Shoes > Running Shoes"),
    ]
