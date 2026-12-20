"""Pytest fixtures: builds a scratch schema from the repo's SQL scripts and loads the fixtures.

Run with a PostgreSQL database that the test user can create schemas in:

    $env:TEST_DATABASE_URL = "postgresql://postgres@localhost:5432/ecommerce_test"
    python -m pytest tests

The schema is created and dropped by the session fixture; each test is rolled back.
"""

import os

import psycopg
import pytest

from sql_helpers import schema_setup_statements

SCHEMA = "ecommerce_test"
DSN = os.environ.get("TEST_DATABASE_URL", "postgresql://localhost/ecommerce_test")


def _drop_schema():
    with psycopg.connect(DSN, autocommit=True) as admin:
        admin.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")


@pytest.fixture(scope="session")
def database():
    _drop_schema()
    with psycopg.connect(DSN, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {SCHEMA}")

    conn = psycopg.connect(DSN, options=f"-c search_path={SCHEMA}")
    try:
        for statement in schema_setup_statements():
            conn.execute(statement)
        conn.execute("SELECT seed_test_data()")
        conn.commit()
        yield conn
    finally:
        conn.close()
        _drop_schema()


@pytest.fixture
def db(database):
    """Connection for one test. Anything the test writes is rolled back afterwards."""
    yield database
    database.rollback()
