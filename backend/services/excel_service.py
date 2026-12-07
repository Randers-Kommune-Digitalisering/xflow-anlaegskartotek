"""Generate Excel exports containing approved changes across departments."""

from collections.abc import Sequence
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import (
    AnnualRound,
    ApprovalStatus,
    ChangeType,
    Department,
    IncomingXflowReport,
    ReportedChange,
    RoundDepartment,
    Submission,
)


HEADER_FILL = PatternFill(
    start_color="1F4E78",
    end_color="1F4E78",
    fill_type="solid",
)
HEADER_FONT = Font(color="FFFFFF", bold=True)
TITLE_FONT = Font(size=14, bold=True, color="1F4E78")
LABEL_FONT = Font(color="1F4E78", bold=True)

PROPERTY = "Ejendom"
TECHNICAL = "Teknisk anlæg"
INVENTORY = "Inventar"
LEASING = "Leasing"


def create_approved_changes_excel(
    session: Session,
    annual_round_id: int,
) -> bytes:
    """Create an Excel workbook containing approved changes for a round.

    :param session: SQLAlchemy session owned by the caller.
    :param annual_round_id: ID of the annual round to export.
    :return: The generated Excel workbook as bytes.
    :raises ValueError: If the annual round or change category is invalid.
    """
    annual_round = session.get(AnnualRound, annual_round_id)
    if annual_round is None:
        raise ValueError("Annual round not found")

    statement = (
        select(
            ReportedChange,
            Department.profit_center_text,
            IncomingXflowReport.contact_name,
            IncomingXflowReport.contact_phone,
        )
        .join(Submission, ReportedChange.submission_id == Submission.id)
        .join(
            RoundDepartment,
            Submission.round_department_id == RoundDepartment.id,
        )
        .join(Department, RoundDepartment.department_id == Department.id)
        .outerjoin(
            IncomingXflowReport,
            IncomingXflowReport.submission_id == Submission.id,
        )
        .where(
            RoundDepartment.annual_round_id == annual_round_id,
            ReportedChange.approval_status == ApprovalStatus.APPROVED,
        )
        .order_by(Department.profit_center_text, ReportedChange.id)
    )

    approved_changes = session.execute(statement).all()
    rows = [
        _make_export_row(
            change,
            department_name,
            contact_name,
            contact_phone,
        )
        for change, department_name, contact_name, contact_phone in approved_changes
    ]

    workbook = Workbook()
    workbook.remove(workbook.active)

    _write_property_sheet(workbook, rows)  # TODO: Kald funktioner med parameter
    _write_technical_sheet(workbook, rows)  # TODO: Kald funktioner med parameter
    _write_inventory_sheet(workbook, rows)  # TODO: Kald funktioner med parameter
    _write_leasing_sheet(workbook, rows)  # TODO: Kald funktioner med parameter

    if not workbook.worksheets:
        sheet = workbook.create_sheet("Godkendte ændringer")
        sheet["A1"] = "Ingen godkendte ændringer i denne års-runde."

    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A3"
        sheet.sheet_view.showGridLines = True
        auto_adjust_columns(sheet)  # TODO: Kald funktion med parameter

    output = BytesIO()
    workbook.save(output)

    return output.getvalue()


def _make_export_row(
    change: ReportedChange,
    department_name: str,
    contact_name: str | None,
    contact_phone: str | None,
) -> dict[str, object]:
    """Convert a database change to a row for the existing workbook layout."""
    notes = change.notes or ""
    category = _get_category(change.change_type, notes)  # TODO: Kald funktion med parameter
    detail = _notes_after_category(notes, category)  # TODO: Kald funktion med parameter

    return {
        "category": category,
        "change_type": change.change_type,
        "description": change.description or "",
        "voucher_number": change.voucher_number or "",
        "change_date": change.change_date,
        "amount": change.amount,
        "year": _value_after_label(detail, "Årgang"),  # TODO: Kald funktion med parameter
        "remarks": detail,
        "department": department_name,
        "contact_name": contact_name or "",
        "contact_phone": contact_phone or "",
    }


def _get_category(change_type: ChangeType, notes: str) -> str:
    """Determine the existing workbook category for a change."""
    if change_type in (
        ChangeType.LEASE_AGREEMENT,
        ChangeType.LEASE_TERMINATION,
    ):
        return LEASING

    if change_type == ChangeType.IMPROVEMENT:
        return PROPERTY

    category = notes.splitlines()[0].strip() if notes.splitlines() else ""
    if category not in (PROPERTY, TECHNICAL, INVENTORY):
        raise ValueError(
            "Approved change is missing a valid category in its notes",
        )

    return category


def _notes_after_category(notes: str, category: str) -> str:
    """Return note text after the category marker, if one is present."""
    lines = notes.splitlines()
    if lines and lines[0].strip() == category:
        lines = lines[1:]

    return "\n".join(line.strip() for line in lines if line.strip())


def _value_after_label(text: str, label: str) -> str:
    """Find a value written as 'label: value' in a note."""
    for line in text.splitlines():
        key, separator, value = line.partition(":")
        if separator and key.strip() == label:
            return value.strip()

    return ""


# TODO: Mangler doc strings
def _records_for(
    rows: Sequence[dict[str, object]],
    category: str,
    change_type: ChangeType,
) -> list[dict[str, object]]:
    return [
        row
        for row in rows
        if row["category"] == category and row["change_type"] == change_type
    ]


# TODO: Mangler doc strings
def _write_property_sheet(
    workbook: Workbook,
    rows: Sequence[dict[str, object]],
) -> None:
    sheet = workbook.create_sheet("Grunde og bygninger")
    row_number = 1

    sections = (
        (
            "Anskaffede ejendomme",
            PROPERTY,
            ChangeType.ACQUISITION,
            [
                ("Beskrivelse", "description"),
                ("Bilagsnr.", "voucher_number"),
                ("Dato", "change_date"),
                ("Pris", "amount"),
                ("Afdeling", "department"),
                ("Udfyldt af", "contact_name"),
                ("Telefon", "contact_phone"),
            ],
        ),
        (
            "Afhændede ejendomme",
            PROPERTY,
            ChangeType.DISPOSAL,
            [
                ("Beskrivelse", "description"),
                ("Bilagsnr.", "voucher_number"),
                ("Dato", "change_date"),
                ("Pris", "amount"),
                ("Afdeling", "department"),
                ("Udfyldt af", "contact_name"),
                ("Telefon", "contact_phone"),
            ],
        ),
        (
            "Væsentlige forbedringer/renoveringer",
            PROPERTY,
            ChangeType.IMPROVEMENT,
            [
                ("Beskrivelse", "description"),
                ("Bilagsnr.", "voucher_number"),
                ("Dato", "change_date"),
                ("Pris", "amount"),
                ("Afdeling", "department"),
                ("Udfyldt af", "contact_name"),
                ("Telefon", "contact_phone"),
            ],
        ),
    )

    for title, category, change_type, columns in sections:
        row_number = write_section(  # TODO: Kald funktioner med parameter
            sheet,
            row_number,
            title,
            _records_for(rows, category, change_type),  # TODO: Kald funktion med parameter
            columns,
        )

    if row_number == 1:
        workbook.remove(sheet)


# TODO: Mangler doc strings
def _write_technical_sheet(
    workbook: Workbook,
    rows: Sequence[dict[str, object]],
) -> None:
    sheet = workbook.create_sheet(
        "Tekniske anlæg, maskiner, større specialudstyr og transportmidler",
    )
    row_number = 1

    sections = (
        (
            "Anskaffede anlæg, maskiner, større specialudstyr og transportmidler",
            ChangeType.ACQUISITION,
        ),
        (
            "Afhaendede anlæg, maskiner, større specialudstyr og transportmidler",
            ChangeType.DISPOSAL,
        ),
    )

    for title, change_type in sections:
        row_number = write_section(  # TODO: Kald funktioner med parameter
            sheet,
            row_number,
            title,
            _records_for(rows, TECHNICAL, change_type),  # TODO: Kald funktion med parameter
            [
                ("Beskrivelse", "description"),
                ("Bilagsnr.", "voucher_number"),
                ("Pris", "amount"),
                ("Årgang", "year"),
                ("Afdeling", "department"),
                ("Udfyldt af", "contact_name"),
                ("Telefon", "contact_phone"),
            ],
        )

    if row_number == 1:
        workbook.remove(sheet)


# TODO: Mangler doc strings
def _write_inventory_sheet(
    workbook: Workbook,
    rows: Sequence[dict[str, object]],
) -> None:
    sheet = workbook.create_sheet(
        "Inventar, herunder computere og andet IT-udstyr",
    )
    row_number = 1

    sections = (
        ("Anskaffet inventar, computere og andet IT-udstyr", ChangeType.ACQUISITION),
        ("Afhændet inventar, computere og andet IT-udstyr", ChangeType.DISPOSAL),
    )

    for title, change_type in sections:
        row_number = write_section(  # TODO: Kald funktioner med parameter
            sheet,
            row_number,
            title,
            _records_for(rows, INVENTORY, change_type),  # TODO: Kald funktion med parameter
            [
                ("Beskrivelse", "description"),
                ("Bilagsnr.", "voucher_number"),
                ("Pris", "amount"),
                ("Årgang", "year"),
                ("Afdeling", "department"),
                ("Udfyldt af", "contact_name"),
                ("Telefon", "contact_phone"),
            ],
        )

    if row_number == 1:
        workbook.remove(sheet)


# TODO: Mangler doc strings
def _write_leasing_sheet(
    workbook: Workbook,
    rows: Sequence[dict[str, object]],
) -> None:
    sheet = workbook.create_sheet("Leasingaftaler")
    row_number = 1

    row_number = write_section(  # TODO: Kald funktioner med parameter
        sheet,
        row_number,
        "Indgåede leasingaftaler",
        _records_for(rows, LEASING, ChangeType.LEASE_AGREEMENT),  # TODO: Kald funktion med parameter
        [
            ("Beskrivelse", "description"),
            ("Bemærkninger", "remarks"),
            ("Afdeling", "department"),
            ("Udfyldt af", "contact_name"),
            ("Telefon", "contact_phone"),
        ],
    )
    row_number = write_section(  # TODO: Kald funktioner med parameter
        sheet,
        row_number,
        "Opsagte leasingaftaler",
        _records_for(rows, LEASING, ChangeType.LEASE_TERMINATION),  # TODO: Kald funktion med parameter
        [
            ("Beskrivelse", "description"),
            ("Bemærkninger", "remarks"),
            ("Afdeling", "department"),
            ("Udfyldt af", "contact_name"),
            ("Telefon", "contact_phone"),
        ],
    )

    if row_number == 1:
        workbook.remove(sheet)


# TODO: Privat funktion
def write_section(
    sheet: Worksheet,
    start_row: int,
    title: str,
    records: Sequence[dict[str, object]],
    columns: Sequence[tuple[str, str]],
) -> int:
    """Write a titled section and its table if it has records."""
    if not records:
        return start_row

    title_cell = sheet.cell(start_row, 1)

    if " over " in title or " under " in title:
        word = "over" if " over " in title else "under"
        before, after = title.split(word, 1)
        normal = InlineFont(sz=14, b=True, color="1F4E78")
        underlined = InlineFont(sz=14, b=True, u="single", color="1F4E78")
        title_cell.value = CellRichText(
            TextBlock(normal, before),
            TextBlock(underlined, word),
            TextBlock(normal, after),
        )
    else:
        title_cell.value = title
        title_cell.font = TITLE_FONT

    write_table(sheet, start_row + 1, records, columns)  # TODO: Kald funktioner med parameter
    return start_row + max(7, len(records) + 3)


# TODO: Privat funktion
def write_table(
    sheet: Worksheet,
    start_row: int,
    records: Sequence[dict[str, object]],
    columns: Sequence[tuple[str, str]],
) -> None:
    """Write a formatted table of changes."""
    for column_number, (header, _) in enumerate(columns, start=1):
        cell = sheet.cell(start_row, column_number, header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="left")

    for row_number, record in enumerate(records, start=start_row + 1):
        for column_number, (_, key) in enumerate(columns, start=1):
            sheet.cell(
                row_number,
                column_number,
                record.get(key, ""),
            )


# TODO: Private funktion
def auto_adjust_columns(sheet: Worksheet) -> None:
    """Adjust worksheet column widths to fit their contents."""
    for column in sheet.columns:
        max_length = 0
        column_letter = get_column_letter(column[0].column)

        for cell in column:
            if cell.value is not None:
                max_length = max(max_length, len(str(cell.value)))

        sheet.column_dimensions[column_letter].width = min(
            max(max_length + 3, 15),
            60,
        )
