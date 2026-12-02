from collections.abc import Iterator

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import AnnualRound, AssetImport, Base, ImportStatus
from app.routes.import_routes import api


class SqliteDatabaseManager:
    def __init__(self, session_factory: sessionmaker) -> None:
        self.session_factory = session_factory

    def get_session(self) -> Session:
        return self.session_factory()


@pytest.fixture
def client(session_factory: sessionmaker) -> FlaskClient:
    app = Flask(__name__)
    app.register_blueprint(api)
    app.extensions["database_manager"] = SqliteDatabaseManager(
        session_factory,
    )
    return app.test_client()


def test_list_imports_returns_404_for_unknown_round(
    client: FlaskClient,
) -> None:
    response = client.get("/api/annual-rounds/99/imports")

    assert response.status_code == 404


def test_list_imports_returns_imports_for_round(
    client: FlaskClient,
) -> None:
    response = client.get("/api/annual-rounds/1/imports")

    assert response.status_code == 200
    body = response.get_json()
    assert body["active_import_id"] is None
    assert {item["id"] for item in body["imports"]} == {1, 2}


def test_activate_completed_import_sets_active_import(
    client: FlaskClient,
    session_factory: sessionmaker,
) -> None:
    response = client.post("/api/annual-rounds/1/imports/1/activate")

    assert response.status_code == 200
    with session_factory() as session:
        assert session.get(AnnualRound, 1).active_import_id == 1


def test_activate_failed_import_is_rejected(
    client: FlaskClient,
    session_factory: sessionmaker,
) -> None:
    response = client.post("/api/annual-rounds/1/imports/2/activate")

    assert response.status_code == 400
    with session_factory() as session:
        assert session.get(AnnualRound, 1).active_import_id is None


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
        session.add_all([
            AssetImport(
                id=1,
                annual_round_id=1,
                filename="register.xlsx",
                status=ImportStatus.COMPLETED,
            ),
            AssetImport(
                id=2,
                annual_round_id=1,
                filename="failed.xlsx",
                status=ImportStatus.FAILED,
            ),
        ])
        session.commit()

    yield factory
    engine.dispose()