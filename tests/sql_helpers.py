"""Helpers that run the repository's PostgreSQL scripts from the tests.

Queries are looked up by a distinctive substring (a "marker") so the tests execute the
statements stored in the SQL files rather than copies of them.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = REPO_ROOT / "Data Model" / "sql"
SEED_FILE = Path(__file__).resolve().parent / "sql" / "seed_functions.sql"

# psql-style :name placeholders. The lookbehind keeps PostgreSQL "::" casts intact.
_PLACEHOLDER = re.compile(r"(?<![:\w]):([A-Za-z_]\w*)")

# Scripts that build the schema, in README load order. Each entry lists substrings of
# statements to skip: MySQL-only text-search DDL cannot run on PostgreSQL.
SCHEMA_SCRIPTS = (
    ("create-ecommerce-product-0203-21-11-2026.sql", ()),
    ("popular-product-recommendation-1860-05-12-2026.sql", ()),
    ("select-subcategories-2332-22-11-2026.sql", ()),
    ("sale-history-2156-21-11-2026.sql", ()),
    ("text-search-2348-12-12-2026.sql", ("FULLTEXT",)),
)


def split_statements(script):
    """Split a PostgreSQL script on top-level semicolons.

    Semicolons inside quotes, $$ bodies or -- comments are ignored, and the comments are
    removed from the returned statements.
    """
    statements = []
    current = []
    in_dollar_quote = False
    i = 0
    while i < len(script):
        if in_dollar_quote:
            if script.startswith("$$", i):
                in_dollar_quote = False
                current.append("$$")
                i += 2
            else:
                current.append(script[i])
                i += 1
        elif script.startswith("--", i):
            end = script.find("\n", i)
            i = len(script) if end == -1 else end
        elif script[i] in "'\"":
            quote = script[i]
            j = i + 1
            while j < len(script):
                if script[j] == quote:
                    if j + 1 < len(script) and script[j + 1] == quote:
                        j += 2
                        continue
                    break
                j += 1
            current.append(script[i : j + 1])
            i = j + 1
        elif script.startswith("$$", i):
            in_dollar_quote = True
            current.append("$$")
            i += 2
        elif script[i] == ";":
            statement = "".join(current).strip()
            if statement:
                statements.append(statement)
            current = []
            i += 1
        else:
            current.append(script[i])
            i += 1

    tail = "".join(current).strip()
    if tail:
        statements.append(tail)
    return statements


def load_statements(path, skip_markers=()):
    script = Path(path).read_text(encoding="utf-8")
    return [s for s in split_statements(script) if not any(m in s for m in skip_markers)]


def has_placeholder(statement):
    return _PLACEHOLDER.search(statement) is not None


def schema_setup_statements():
    """DDL statements that build the schema, followed by the fixture functions.

    Statements with :placeholders are queries rather than DDL, so they are left for the tests.
    """
    statements = []
    for file_name, skip_markers in SCHEMA_SCRIPTS:
        for statement in load_statements(SQL_DIR / file_name, skip_markers):
            if not has_placeholder(statement):
                statements.append(statement)
    statements.extend(load_statements(SEED_FILE))
    return statements


def find_statement(file_name, marker):
    matches = [s for s in load_statements(SQL_DIR / file_name) if marker in s]
    if len(matches) != 1:
        raise LookupError(
            f"expected exactly one statement containing {marker!r} in {file_name}, found {len(matches)}"
        )
    return matches[0]


def query(conn, file_name, marker, params=None):
    """Run the statement identified by marker from a script and return all rows."""
    sql = _PLACEHOLDER.sub(r"%(\1)s", find_statement(file_name, marker))
    return conn.execute(sql, params).fetchall()
