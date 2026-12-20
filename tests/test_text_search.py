import pytest

from sql_helpers import query

SCRIPT = "text-search-2348-12-12-2026.sql"
SEARCH_MARKER = "plainto_tsquery('english', :search_term)"


@pytest.mark.parametrize(
    "search_term, expected_ids",
    [
        ("running", [4, 5, 10]),  # name match (4, 5, 10) and description match "morning runs" (10)
        ("cotton", [1]),
        ("winter", [8]),  # matches only the short description
        ("wireless headphones", [6]),
        ("spaceship", []),
    ],
)
def test_search_matches_name_or_short_description(db, search_term, expected_ids):
    rows = query(db, SCRIPT, SEARCH_MARKER, {"search_term": search_term})

    assert sorted(row[0] for row in rows) == expected_ids


def test_search_hides_deleted_products(db):
    rows = query(db, SCRIPT, SEARCH_MARKER, {"search_term": "sneakers"})

    assert rows == []
