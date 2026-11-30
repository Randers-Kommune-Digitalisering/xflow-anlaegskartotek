"""Tests for importing annual asset registers."""

from collections.abc import Iterator
from pathlib import Path

import openpyxl
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    AnnualRound,
    Base,
    DepartmentStatus,
    ImportStatus,
    RoundDepartment,
)
from app.services.import_service import import_asset_register


HEADERS = (
    "Anlægsnr.",
    "Inst.type",
    "Kategori",
    "Profitcenter",
    "Betegnelse",
    "Supplerende oplysninger",
    "Bogført værdi",
    "Ansvarlig mail",
    "Ansvarlig navn",
    "Ansk.dato",
)


@pytest.fixture
def session() -> Iterator[Session]:
    """Create a temporary database and annual round for a test."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)

    with session_factory() as db_session:
        db_session.add(AnnualRound(fiscal_year=2026))
        db_session.commit()
        yield db_session

    engine.dispose()


def make_asset_row(asset_number: str, profit_center: str) -> dict:
    """Return one valid asset row for the Excel import."""
    return {
        "Anlægsnr.": asset_number,
        "Inst.type": "Institution",
        "Kategori": "Testkategori",
        "Profitcenter": profit_center,
        "Betegnelse": "Testanlæg",
        "Supplerende oplysninger": None,
        "Bogført værdi": 1000,
        "Ansvarlig mail": None,
        "Ansvarlig navn": None,
        "Ansk.dato": None,
    }


def test_successful_import_creates_one_round_department_per_department(
    session: Session,
    tmp_path: Path,
) -> None:
    file_path = make_excel_file(
        tmp_path,
        [
            make_asset_row("A-001", "Skole Nord"),
            make_asset_row("A-002", "Skole Nord"),
            make_asset_row("A-003", "Skole Syd"),
        ],
    )

    imported = import_asset_register(
        session=session,
        annual_round_id=1,
        file_path=file_path,
    )

    round_departments = session.scalars(
        select(RoundDepartment),
    ).all()

    assert imported.status == ImportStatus.COMPLETED
    assert len(round_departments) == 2
    assert {
        row.department.profit_center_text
        for row in round_departments
    } == {"Skole Nord", "Skole Syd"}


def test_reimport_does_not_duplicate_or_reset_round_department(
    session: Session,
    tmp_path: Path,
) -> None:
    file_path = make_excel_file(
        tmp_path,
        [make_asset_row("A-001", "Skole Nord")],
    )

    import_asset_register(
        session=session,
        annual_round_id=1,
        file_path=file_path,
    )

    round_department = session.scalar(
        select(RoundDepartment),
    )
    assert round_department is not None
    round_department.status = DepartmentStatus.SENT
    session.commit()

    second_import = import_asset_register(
        session=session,
        annual_round_id=1,
        file_path=file_path,
    )

    round_departments = session.scalars(
        select(RoundDepartment),
    ).all()

    assert second_import.status == ImportStatus.COMPLETED
    assert len(round_departments) == 1
    assert round_departments[0].status == DepartmentStatus.SENT


def test_failed_import_does_not_create_round_departments(
    session: Session,
    tmp_path: Path,
) -> None:
    file_path = make_excel_file(
        tmp_path,
        [
            make_asset_row("A-001", "Skole Nord"),
            make_asset_row("A-001", "Skole Nord"),
        ],
    )

    imported = import_asset_register(
        session=session,
        annual_round_id=1,
        file_path=file_path,
    )

    round_departments = session.scalars(
        select(RoundDepartment),
    ).all()

    assert imported.status == ImportStatus.FAILED
    assert imported.error_count == 1
    assert round_departments == []


def test_import_changes_are_rolled_back_with_caller_transaction(
    session: Session,
    tmp_path: Path,
) -> None:
    file_path = make_excel_file(
        tmp_path,
        [make_asset_row("A-001", "Skole Nord")],
    )

    import_asset_register(
        session=session,
        annual_round_id=1,
        file_path=file_path,
    )

    session.rollback()

    round_departments = session.scalars(
        select(RoundDepartment),
    ).all()

    assert round_departments == []


def make_excel_file(
    tmp_path: Path,
    rows: list[dict],
) -> str:
    """Create an Excel file in the format expected by the importer."""
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Til script"
    sheet.append(HEADERS)

    for row in rows:
        sheet.append([row.get(header) for header in HEADERS])

    file_path = tmp_path / "asset-register.xlsx"
    workbook.save(file_path)
    workbook.close()
    return str(file_path)