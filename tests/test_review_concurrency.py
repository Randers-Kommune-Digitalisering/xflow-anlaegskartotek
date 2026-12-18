"""Verify department review mutations serialize on PostgreSQL."""

import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from api_endpoints import api
from flask import Flask
from models import (AnnualRound, ApprovalStatus, Base, ChangeReview,
                    ChangeType, Department, DepartmentStatus, ReportedChange,
                    RoundDepartment, RoundStatus, Submission, SubmissionSource)
from psycopg import sql
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker


@pytest.mark.parametrize("second_action", ["review", "same_change", "update", "create"])
def test_concurrent_department_mutations(second_action: str) -> None:
    """Wait for the parent lock before reading or writing changes."""
    database_url = os.environ.get("TEST_POSTGRES_DSN")
    if not database_url:
        pytest.skip("Set TEST_POSTGRES_DSN to run PostgreSQL concurrency tests.")

    schema = f"test_review_{uuid.uuid4().hex}"
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))

    engine = create_engine(
        "postgresql+psycopg://",
        creator=lambda: psycopg.connect(
            database_url,
            options=f"-csearch_path={schema} -clock_timeout=5000",
        ),
    )
    try:
        Base.metadata.create_all(engine)
        sessions = sessionmaker(bind=engine, expire_on_commit=False)
        with sessions.begin() as session:
            session.add_all([
                AnnualRound(id=1, fiscal_year=2026, status=RoundStatus.ACTIVE),
                Department(id=1, profit_center_text="Example"),
                RoundDepartment(
                    id=1,
                    annual_round_id=1,
                    department_id=1,
                    status=DepartmentStatus.UNDER_REVIEW,
                ),
                Submission(round_department_id=1, source=SubmissionSource.MANUAL),
            ])
            session.flush()
            session.add_all([
                ReportedChange(
                    submission_id=1, change_type=ChangeType.ACQUISITION,
                    approval_status=ApprovalStatus.PENDING,
                ),
                ReportedChange(
                    submission_id=1, change_type=ChangeType.ACQUISITION,
                    approval_status=ApprovalStatus.PENDING,
                ),
            ])

        class DatabaseManager:
            def get_session(self) -> Session:
                return sessions()

        app = Flask(__name__)
        app.register_blueprint(api)
        app.extensions["database_manager"] = DatabaseManager()
        first_locked = threading.Event()
        second_attempted = threading.Event()

        @event.listens_for(engine, "before_cursor_execute")
        def before_execute(
                conn: object, cursor: object, statement: str,
                parameters: object, context: object, executemany: bool,
        ) -> None:
            if "FOR UPDATE" in statement.upper() and first_locked.is_set():
                second_attempted.set()

        @event.listens_for(engine, "after_cursor_execute")
        def after_execute(
                conn: object, cursor: object, statement: str,
                parameters: object, context: object, executemany: bool,
        ) -> None:
            if "FOR UPDATE" in statement.upper() and not first_locked.is_set():
                first_locked.set()
                if not second_attempted.wait(timeout=5):
                    raise TimeoutError("Second mutation did not attempt the parent lock")

        base = "/api/annual-rounds/1/reported-changes"
        values = {
            "change_type": "acquisition",
            "description": "Example",
            "category": "Inventar",
        }

        def first_review() -> int:
            with app.test_client() as client:
                return client.post(f"{base}/1/review", json={"status": "approved"}).status_code

        def second_mutation() -> int:
            if not first_locked.wait(timeout=5):
                raise TimeoutError("First mutation did not lock the parent")

            with app.test_client() as client:
                if second_action == "create":
                    return client.post(base, json={**values, "round_department_id": 1}).status_code

                if second_action == "update":
                    return client.patch(f"{base}/1", json=values).status_code

                change_id = 1 if second_action == "same_change" else 2
                return client.post(
                    f"{base}/{change_id}/review", json={"status": "rejected"},
                ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(first_review)
            second = pool.submit(second_mutation)
            assert first.result(timeout=15) == 200
            assert second.result(timeout=15) == (201 if second_action == "create" else 200)

        with sessions() as session:
            department = session.get(RoundDepartment, 1)
            assert department.status == (
                DepartmentStatus.COMPLETED
                if second_action == "review"
                else DepartmentStatus.UNDER_REVIEW
            )
            reviews = session.scalars(
                select(ChangeReview).where(ChangeReview.reported_change_id == 1)
                .order_by(ChangeReview.id),
            ).all()
            assert reviews[0].previous_status == ApprovalStatus.PENDING
            if second_action in ("same_change", "update"):
                assert reviews[1].previous_status == ApprovalStatus.APPROVED
    finally:
        engine.dispose()
        with psycopg.connect(database_url, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)),
            )
