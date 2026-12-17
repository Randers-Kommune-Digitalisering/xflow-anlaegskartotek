"""Generate Excel exports containing approved changes across departments."""

from collections.abc import Sequence
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import func, select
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
            RoundDepartment.id,
            Department.profit_center_text,
            func.coalesce(
                Submission.contact_name,
                IncomingXflowReport.contact_name,
            ),
            func.coalesce(
                Submission.contact_phone,
                IncomingXflowReport.contact_phone,
            ),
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
    rows = []
    seen_change_keys: set[tuple[object, ...]] = set()
    for (
        change,
        round_department_id,
        department_name,
        contact_name,
        contact_phone,
    ) in approved_changes:
        row = _make_export_row(
            change=change,
            department_name=department_name,
            contact_name=contact_name,
            contact_phone=contact_phone,
        )
        voucher_number = (change.voucher_number or "").strip()
        if voucher_number:
            change_key = (
                round_department_id,
                row["category"],
                row["change_type"],
                row["description"],
                voucher_number,
                row["change_date"],
                row["amount"],
                row["year"],
                row["remarks"],
            )
            if change_key in seen_change_keys:
                continue

            seen_change_keys.add(change_key)

        rows.append(row)

    workbook = Workbook()
    workbook.remove(workbook.active)

    asset_columns = [
        ("Anlægstype", "category"),
        ("Beskrivelse", "description"),
        ("Bilagsnr.", "voucher_number"),
        ("Dato", "change_date"),
        ("Pris", "amount"),
        ("Årgang", "year"),
        ("Afdeling", "department"),
        ("Udfyldt af", "contact_name"),
        ("Telefon", "contact_phone"),
    ]
    _write_change_sheet(
        workbook=workbook,
        title="Anskaffelser",
        rows=rows,
        change_type=ChangeType.ACQUISITION,
        columns=asset_columns,
    )
    _write_change_sheet(
        workbook=workbook,
        title="Afgange",
        rows=rows,
        change_type=ChangeType.DISPOSAL,
        columns=asset_columns,
    )
    _write_change_sheet(
        workbook=workbook,
        title="Ændringer",
        rows=rows,
        change_type=ChangeType.IMPROVEMENT,
        columns=[
            ("Anlægstype", "category"),
            ("Beskrivelse", "description"),
            ("Bilagsnr.", "voucher_number"),
            ("Dato", "change_date"),
            ("Pris", "amount"),
            ("Bemærkninger", "remarks"),
            ("Afdeling", "department"),
            ("Udfyldt af", "contact_name"),
            ("Telefon", "contact_phone"),
        ],
    )
    _write_leasing_sheet(workbook=workbook, rows=rows)

    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A2"
        sheet.sheet_view.showGridLines = True
        _auto_adjust_columns(sheet=sheet)

    output = BytesIO()
    workbook.save(output)

    return output.getvalue()


def _make_export_row(
    change: ReportedChange,
    department_name: str,
    contact_name: str | None,
    contact_phone: str | None,
) -> dict[str, object]:
    """Convert a database change to a row for the Excel export.

    :param change: The reported change object from the database.
    :param department_name: The name of the department associated with the change.
    :param contact_name: The name of the contact person for the department.
    :param contact_phone: The phone number of the contact person.
    :return: A dictionary representing the row for the workbook.
    """
    notes = change.notes or ""
    category = _get_category(change_type=change.change_type, notes=notes)
    detail = _notes_after_category(notes=notes, category=category)

    return {
        "category": category,
        "change_type": change.change_type,
        "description": change.description or "",
        "voucher_number": change.voucher_number or "",
        "change_date": change.change_date,
        "amount": change.amount,
        "year": _value_after_label(text=detail, label="Årgang"),
        "remarks": detail,
        "leasing_type": (
            "Indgået"
            if change.change_type == ChangeType.LEASE_AGREEMENT
            else "Opsagt"
        ),
        "department": department_name,
        "contact_name": contact_name or "",
        "contact_phone": contact_phone or "",
    }


def _get_category(change_type: ChangeType, notes: str) -> str:
    """
    Determine the existing workbook category for a change.

    :param change_type: The type of change being reported.
    :param notes: The notes being associated with the change.
    :return: The determined category for the change.
    :raises ValueError: If the category is not valid for the change.
    """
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
    """
    Return note text after the category marker, if one is present.

    :param notes: The full notes text.
    :param category: The category to look for at the start of the notes.
    :return: The notes text after the category marker.
    """
    lines = notes.splitlines()
    if lines and lines[0].strip() == category:
        lines = lines[1:]

    return "\n".join(line.strip() for line in lines if line.strip())


def _value_after_label(text: str, label: str) -> str:
    """
    Find a value written as 'label: value' in a note.

    :param text: the full text to search within.
    :param label: The label to search for at the start of a line.
    :return: The value associated with the label, or an empty string if not found.
    """
    for line in text.splitlines():
        key, separator, value = line.partition(":")
        if separator and key.strip() == label:
            return value.strip()

    return ""


def _records_for_type(
    rows: Sequence[dict[str, object]],
    change_type: ChangeType,
) -> list[dict[str, object]]:
    """
    Filter rows for a specific change type.

    :param rows: The list of rows to filter.
    :param change_type: The change type to filter by.
    :return: A list of rows matching the specified change type.
    """
    return [
        row
        for row in rows
        if row["change_type"] == change_type
    ]


def _records_for(
    rows: Sequence[dict[str, object]],
    category: str,
    change_type: ChangeType,
) -> list[dict[str, object]]:
    """Filter rows for a category and change type."""
    return [
        row
        for row in rows
        if row["category"] == category and row["change_type"] == change_type
    ]


def _write_change_sheet(
    workbook: Workbook,
    title: str,
    rows: Sequence[dict[str, object]],
    change_type: ChangeType,
    columns: Sequence[tuple[str, str]],
) -> None:
    """Write all changes of one type to a consistently structured sheet."""
    sheet = workbook.create_sheet(title)
    _write_table(
        sheet=sheet,
        start_row=1,
        records=_records_for_type(rows=rows, change_type=change_type),
        columns=columns,
    )


def _write_property_sheet(
    workbook: Workbook,
    rows: Sequence[dict[str, object]],
) -> None:
    """
    Write the property sheet to the workbook.

    :param workbook: The workbook to write to.
    :param rows: The rows of data to include in the sheet.
    """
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
        row_number = _write_section(
            sheet=sheet,
            start_row=row_number,
            title=title,
            records=_records_for(rows, category, change_type),
            columns=columns,
        )

    if row_number == 1:
        workbook.remove(sheet)


def _write_technical_sheet(
    workbook: Workbook,
    rows: Sequence[dict[str, object]],
) -> None:
    """
    Write the technical sheet to the workbook.

    :param workbook: The workbook to write to.
    :param rows: The rows of data to include in the sheet.
    """
    sheet = workbook.create_sheet(
        "Tekniske anlæg",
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
        row_number = _write_section(
            sheet=sheet,
            start_row=row_number,
            title=title,
            records=_records_for(
                rows=rows,
                category=TECHNICAL,
                change_type=change_type),
            columns=[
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


def _write_inventory_sheet(
    workbook: Workbook,
    rows: Sequence[dict[str, object]],
) -> None:
    """
    Write the inventory sheet to the workbook.

    :param workbook: the workbook to write to.
    :param rows: the rows of data to include in the sheet.
    """
    sheet = workbook.create_sheet(
        "Inventar og IT-udstyr",
    )
    row_number = 1

    sections = (
        ("Anskaffet inventar, computere og andet IT-udstyr", ChangeType.ACQUISITION),
        ("Afhændet inventar, computere og andet IT-udstyr", ChangeType.DISPOSAL),
    )

    for title, change_type in sections:
        row_number = _write_section(
            sheet=sheet,
            start_row=row_number,
            title=title,
            records=_records_for(
                rows=rows,
                category=INVENTORY,
                change_type=change_type),
            columns=[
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


def _write_leasing_sheet(
    workbook: Workbook,
    rows: Sequence[dict[str, object]],
) -> None:
    """Write leasing agreements and terminations to one worksheet."""
    sheet = workbook.create_sheet("Leasingaftaler")
    records = [
        row
        for row in rows
        if row["change_type"] in (
            ChangeType.LEASE_AGREEMENT,
            ChangeType.LEASE_TERMINATION,
        )
    ]
    _write_table(
        sheet=sheet,
        start_row=1,
        records=records,
        columns=[
            ("Leasingtype", "leasing_type"),
            ("Beskrivelse", "description"),
            ("Bemærkninger", "remarks"),
            ("Afdeling", "department"),
            ("Udfyldt af", "contact_name"),
            ("Telefon", "contact_phone"),
        ],
    )


def _write_section(
    sheet: Worksheet,
    start_row: int,
    title: str,
    records: Sequence[dict[str, object]],
    columns: Sequence[tuple[str, str]],
) -> int:
    """
    Write a titled section and its table if it has records.

    :param sheet: The worksheet to write to.
    :param start_row: The row to start writing the section at.
    :param title: The title of the section.
    :param records: The records to include in the section's table.
    :param columns: The columns of the table, as tuples of (header, key).
    :return: The row number after the section.
    """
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

    _write_table(
        sheet=sheet,
        start_row=start_row + 1,
        records=records,
        columns=columns)
    return start_row + max(7, len(records) + 3)


def _write_table(
    sheet: Worksheet,
    start_row: int,
    records: Sequence[dict[str, object]],
    columns: Sequence[tuple[str, str]],
) -> None:
    """
    Write a formatted table of changes.

    :param sheet: The worksheet to write to.
    :param start_row: the row to start writing the table at.
    :param records: The records to include in the table.
    :param columns: The columns of the table, as tuples of (header, key).
    """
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


def _auto_adjust_columns(sheet: Worksheet) -> None:
    """
    Adjust worksheet column widths to fit their contents.

    :param sheet: The worksheet to adjust.
    """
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
