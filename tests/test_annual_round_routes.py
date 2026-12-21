from __future__ import annotations

from datetime import date
from types import TracebackType

from flask import Flask
from flask.testing import FlaskClient

from app.models import AnnualRound, RoundStatus
from app.routes.xflow_routes import api


class FakeScalarResult:
    def __init__(self, rounds: list[AnnualRound]) -> None:
        self.rounds = rounds

    def all(self) -> list[AnnualRound]:
        return self.rounds


class FakeSession:
    def __init__(self, rounds: list[AnnualRound]) -> None:
        self.rounds = rounds

    def __enter__(self) -> FakeSession:
        """Enter the runtime context related to this object."""
        return self

    def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
    ) -> None:
        """Exit the runtime context related to this object."""
        return None

    def scalars(self, statement: object) -> FakeScalarResult:
        return FakeScalarResult(self.rounds)


class FakeDatabaseManager:
    def __init__(self, rounds: list[AnnualRound]) -> None:
        self.rounds = rounds

    def get_session(self) -> FakeSession:
        return FakeSession(self.rounds)


def make_client(rounds: list[AnnualRound]) -> FlaskClient:
    app = Flask(__name__)
    app.register_blueprint(api)
    app.extensions["database_manager"] = FakeDatabaseManager(rounds)
    return app.test_client()


def test_list_annual_rounds_returns_empty_list_when_none_exist() -> None:
    response = make_client([]).get("/api/annual-rounds")

    assert response.status_code == 200
    assert response.get_json() == {"annual_rounds": []}


def test_list_annual_rounds_returns_round_details() -> None:
    annual_round = AnnualRound(
        id=1,
        fiscal_year=2026,
        name="Runde 2026",
        start_date=date(2026, 1, 1),
        deadline=date(2026, 12, 31),
        status=RoundStatus.ACTIVE,
    )

    response = make_client([annual_round]).get("/api/annual-rounds")

    assert response.status_code == 200
    assert response.get_json() == {
        "annual_rounds": [
            {
                "id": 1,
                "fiscal_year": 2026,
                "name": "Runde 2026",
                "start_date": "2026-01-01",
                "deadline": "2026-12-31",
                "status": "active",
            },
        ],
    }