"""Verify imports respect the annual round's terminal status."""

from io import BytesIO

import openpyxl
import pytest
from flask import Flask
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from api_endpoints import api
from models import (
    AnnualRound,
    AssetImport,
    Base,
    ImportStatus,
    RoundDepartment,
    RoundStatus,
)
from services.import_service import REQUIRED_HEADERS


@pytest.mark.parametrize("status", list(RoundStatus))
def test_import_operations_respect_round_status(status: RoundStatus) -> None:
    """Reject completed rounds without changing imports or departments."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    with sessions.begin() as session:
        session.add(AnnualRound(id=1, fiscal_year=2026, status=status))
        session.add(AssetImport(
            id=1,
            annual_round_id=1,
            filename="existing.xlsx",
            status=ImportStatus.COMPLETED,
        ))

    class DatabaseManager:
        def get_session(self) -> Session:
            return sessions()

    app = Flask(__name__)
    app.register_blueprint(api)
    app.extensions["database_manager"] = DatabaseManager()
    client = app.test_client()

    headers = sorted(REQUIRED_HEADERS)
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Til script"
    sheet.append(headers)
    sheet.append([
        {"Anlægsnr.": "123", "Profitcenter": "New department"}.get(header)
        for header in headers
    ])
    file = BytesIO()
    workbook.save(file)
    file.seek(0)

    listing = client.get("/api/annual-rounds/1/imports")
    assert listing.status_code == 200
    assert listing.get_json()["round_status"] == status.value

    upload = client.post(
        "/api/annual-rounds/1/imports",
        data={"file": (file, "assets.xlsx")},
    )
    activation = client.post("/api/annual-rounds/1/imports/1/activate")

    if status == RoundStatus.COMPLETED:
        assert upload.status_code == activation.status_code == 400
        assert upload.get_json()["error"] == "Completed annual rounds cannot be changed"
        assert activation.get_json()["error"] == "Completed annual rounds cannot be changed"
    else:
        assert upload.status_code == 201
        assert activation.status_code == 200

    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(AssetImport)) == (
            1 if status == RoundStatus.COMPLETED else 2
        )
        assert session.scalar(select(func.count()).select_from(RoundDepartment)) == (
            0 if status == RoundStatus.COMPLETED else 1
        )
        assert session.get(AnnualRound, 1).active_import_id == (
            None if status == RoundStatus.COMPLETED else 1
        )
