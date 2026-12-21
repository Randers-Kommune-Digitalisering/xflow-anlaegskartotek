"""PostgreSQL upgrade coverage for the review schema migration."""

import os
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql


@pytest.mark.parametrize("has_reviewed_by", [True, False])
def test_review_schema_migration(has_reviewed_by: bool) -> None:
    """Upgrade old and current schemas without losing existing review data."""
    database_url = os.environ.get("TEST_POSTGRES_DSN")
    if not database_url:
        pytest.skip("Set TEST_POSTGRES_DSN to run PostgreSQL migration tests.")

    migration = (
        Path(__file__).resolve().parents[1]
        / "backend/migrations/001_review_schema.sql"
    ).read_text(encoding="utf-8")
    schema = f"test_migration_{uuid.uuid4().hex}"
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            connection.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
            connection.execute("CREATE TABLE submission (id integer primary key)")
            connection.execute(
                "CREATE TABLE annual_round (id integer primary key, status varchar(32) "
                "NOT NULL CONSTRAINT round_status CHECK (status IN ('draft', 'active', 'completed')))",
            )
            connection.execute(
                "CREATE TABLE change_review (id integer primary key"
                + (", reviewed_by varchar(200) NOT NULL" if has_reviewed_by else "")
                + ")",
            )
            connection.execute("INSERT INTO submission VALUES (1)")
            connection.execute("INSERT INTO annual_round VALUES (1, 'active')")
            if has_reviewed_by:
                connection.execute("INSERT INTO change_review VALUES (1, 'existing reviewer')")
            else:
                connection.execute("INSERT INTO change_review VALUES (1)")

            connection.execute(migration)
            connection.execute(migration)

            connection.execute("UPDATE annual_round SET status = 'paused' WHERE id = 1")
            with pytest.raises(psycopg.errors.CheckViolation):
                connection.execute("UPDATE annual_round SET status = 'invalid' WHERE id = 1")

            connection.execute(
                "UPDATE submission SET contact_name = 'Example', contact_phone = '123' WHERE id = 1",
            )
            connection.execute(
                """INSERT INTO change_review (id, previous_values, new_values)
                   VALUES (2, '{"status": "pending"}', '{"status": "approved"}')""",
            )
            assert connection.execute(
                "SELECT contact_name, contact_phone FROM submission WHERE id = 1",
            ).fetchone() == ("Example", "123")
            assert connection.execute(
                "SELECT previous_values, new_values FROM change_review WHERE id = 2",
            ).fetchone() == ({"status": "pending"}, {"status": "approved"})
            if has_reviewed_by:
                assert connection.execute(
                    "SELECT reviewed_by FROM change_review WHERE id = 1",
                ).fetchone() == ("existing reviewer",)
        finally:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
