from collections.abc import Iterator

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import (
    AnnualRound,
    Base,
    Department,
    DepartmentStatus,
    IncomingXflowReport,
    RoundDepartment,
)
from app.routes.xflow_routes import LIST_FIELDS, api


class SqliteDatabaseManager:
    def __init__(self, session_factory: sessionmaker) -> None:
        self.session_factory = session_factory

    def get_session(self) -> Session:
        return self.session_factory()


@pytest.fixture
def session_factory() -> Iterator[sessionmaker]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    with factory() as session:
        session.add(AnnualRound(id=1, fiscal_year=2026))
        session.add(Department(id=1, profit_center_text="Skole Nord"))
        session.add(
            RoundDepartment(id=1, annual_round_id=1, department_id=1),
        )
        session.add(
            IncomingXflowReport(
                id=1,
                annual_round_id=1,
                institution_name="Skole Nord",
                contact_name="Test Kontakt",
                contact_phone="00000000",
                report_data={
                    section: {field: [] for field in fields}
                    for section, fields in LIST_FIELDS.items()
                },
            ),
        )
        session.commit()

    yield factory
    engine.dispose()


@pytest.fixture
def client(session_factory: sessionmaker) -> FlaskClient:
    app = Flask(__name__)
    app.register_blueprint(api)
    app.extensions["database_manager"] = SqliteDatabaseManager(
        session_factory,
    )
    return app.test_client()


def test_department_choices_returns_404_for_unknown_report(
        client: FlaskClient,
) -> None:
    response = client.get("/api/xflow-reports/99/department-choices")

    assert response.status_code == 404


def test_edpartment_choices_marks_matching_department(
        client: FlaskClient,
) -> None:
    response = client.get("/api/xflow-reports/1/department-choices")

    assert response.status_code == 200
    assert response.get_json() == {
        "departments": [
            {
                "round_department_id": 1,
                "name": "Skole Nord",
                "suggested": True,
            },
        ],
    }


def test_confirm_report_creates_submission(
        client: FlaskClient,
        session_factory: sessionmaker,
) -> None:
    response = client.post(
        "/api/xflow-reports/1/confirm",
        json={"round_department_id": 1}
    )

    assert response.status_code == 201
    submission_id = response.get_json()["submission_id"]

    with session_factory() as session:
        report = session.get(IncomingXflowReport, 1)
        round_department = session.get(RoundDepartment, 1)
        assert report.submission_id == submission_id
        assert round_department.status == DepartmentStatus.ANSWERED


def test_confirm_report_twice_is_rejected(client: FlaskClient) -> None:
    client.post(
        "/api/xflow-reports/1/confirm",
        json={"round_department_id": 1}
    )
    response = client.post(
        "/api/xflow-reports/1/confirm",
        json={"round_department_id": 1}
    )
    assert response.status_code == 400


def test_confirm_report_rejects_invalid_department_id(
        client: FlaskClient,
) -> None:
    response = client.post(
        "/api/xflow-reports/1/confirm",
        json={"round_department_id": "1"},
    )

    assert response.status_code == 400