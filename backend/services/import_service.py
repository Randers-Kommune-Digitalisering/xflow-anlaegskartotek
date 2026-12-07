
"""Service for importing annual asset registers from Excel."""

from decimal import Decimal, InvalidOperation
from pathlib import Path
import re

import datetime
import openpyxl

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import (
    AnnualRound,
    Department,
    ContactPerson,
    DepartmentContact,
    AssetImport,
    ImportedAsset,
    ImportStatus,
    RoundDepartment,
)


# ============================================================
# CONFIGURATION
# ============================================================

SHEET_NAME = "Til script"

REQUIRED_HEADERS = {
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
}


# ============================================================
# MAIN IMPORT SERVICE
# ============================================================
def import_asset_register(
    session: Session,
    annual_round_id: int,
    file_path: str,
) -> AssetImport:
    """
    Import an annual asset register.

    Multiple imports are allowed per annual round.
    Existing imports are never overwritten.

    The caller is responsible for committing or rolling
    back the database transaction.
    """
    annual_round = session.get(
        AnnualRound,
        annual_round_id,
    )

    if not annual_round:
        raise ValueError(
            f"Annual round {annual_round_id} does not exist.",
        )

    # Read and validate Excel before modifying database.
    assets = read_excel(file_path)

    if not assets:
        raise ValueError(
            "No assets found in the Excel file.",
        )

    asset_import = AssetImport(
        annual_round_id=annual_round_id,
        filename=Path(file_path).name,
        status=ImportStatus.PENDING,
        total_rows=len(assets),
    )

    session.add(asset_import)
    session.flush()

    imported_rows = 0
    unmatched_rows = 0
    error_count = 0
    errors = []

    seen_asset_numbers = set()

    department_ids: set[int] = set()

    for asset_data in assets:

        try:
            asset_number = asset_data["asset_number"]

            # Check duplicate asset numbers in this import.
            if asset_number in seen_asset_numbers:
                error_count += 1

                errors.append(
                    f"Row {asset_data['source_row']}: "
                    f"Duplicate asset number '{asset_number}'.",
                )
                continue

            seen_asset_numbers.add(asset_number)

            profit_center = asset_data["profit_center"]

            department = None

            if profit_center:
                department = get_or_create_department(
                    session=session,
                    profit_center_text=profit_center,
                )

                synchronize_contacts(
                    session=session,
                    department=department,
                    names=asset_data["names"],
                    emails=asset_data["emails"],
                )

            else:
                unmatched_rows += 1

            imported_asset = ImportedAsset(
                asset_import_id=asset_import.id,
                department_id=(
                    department.id if department else None
                ),
                asset_number=asset_number,
                institution_type=asset_data["institution_type"],
                category=asset_data["category"],
                profit_center=profit_center,
                description=asset_data["description"],
                supplementary_information=(
                    asset_data["supplementary_information"]
                ),
                book_value=asset_data["book_value"],
                acquisition_date=asset_data["acquisition_date"],
                source_row=asset_data["source_row"],
            )

            session.add(imported_asset)
            if department is not None:
                department_ids.add(department.id)
            imported_rows += 1

        except Exception as exc:
            error_count += 1

            errors.append(
                f"Row {asset_data['source_row']}: {str(exc)}",
            )

    # Save import statistics.
    asset_import.imported_rows = imported_rows
    asset_import.unmatched_rows = unmatched_rows
    asset_import.error_count = error_count

    asset_import.error_description = (
        "\n".join(errors) if errors else None
    )

    asset_import.status = (
        ImportStatus.COMPLETED
        if error_count == 0
        else ImportStatus.FAILED
    )

    session.flush()

    if asset_import.status == ImportStatus.COMPLETED:
        existing_department_ids = set(
            session.scalars(
                select(RoundDepartment.department_id).where(
                    RoundDepartment.annual_round_id == annual_round_id,
                ),
            ),
        )

        for department_id in department_ids - existing_department_ids:
            session.add(
                RoundDepartment(
                    annual_round_id=annual_round_id,
                    department_id=department_id,
                ),
            )

        session.flush()

    return asset_import


# ============================================================
# ACTIVATE IMPORT
# ============================================================

def activate_asset_import(
    session: Session,
    annual_round_id: int,
    asset_import_id: int,
) -> AssetImport:
    """
    Set an existing import as the active importfor an annual round.

    Previous imports are retained.
    :param session: Database session.
    :param annual_round_id: ID of the annual round.
    :param asset_import_id: ID of the asset import to activate.
    :return: The activated AssetImport instance.
    :raises ValueError: If the annual round or asset import does not exist, or if the import is not completed.
    """
    annual_round = session.get(
        AnnualRound,
        annual_round_id,
    )

    if not annual_round:
        raise ValueError(
            f"Annual round {annual_round_id} does not exist.",
        )

    asset_import = session.execute(
        select(AssetImport).where(
            AssetImport.id == asset_import_id,
            AssetImport.annual_round_id == annual_round_id,
        ),
    ).scalar_one_or_none()

    if not asset_import:
        raise ValueError(
            "The specified import does not belong "
            "to this annual round.",
        )

    if asset_import.status != ImportStatus.COMPLETED:
        raise ValueError(
            "Only successfully completed imports "
            "can be activated.",
        )

    annual_round.active_import_id = asset_import.id

    session.flush()

    return asset_import


# ============================================================
# VALUE HELPERS
# ============================================================
# TODO: Privat funktion
def clean_value(value: str | None) -> str | None:
    """Convert Excel values into clean strings.

    :param value: The value to clean.
    :return: Cleaned string or None.
    """
    if value is None:
        return None

    value = str(value).strip()

    if not value or value.lower() == "none":
        return None

    return value


# TODO: Private funktion
def parse_decimal(value: str | int | float | Decimal | None) -> Decimal | None:
    """Convert Danish monetary values to Decimal.

    :param value: The value to convert.
    :return: Decimal representation or None.
    :raises ValueError: If the value cannot be converted to Decimal.
    """
    if value is None or str(value).strip() == "":
        return None

    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))

    value = str(value).strip()
    value = value.replace(" ", "")
    value = value.replace(".", "")
    value = value.replace(",", ".")

    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(
            f"Invalid decimal value: {value}",
        ) from exc


# TODO: Privat funktion
def parse_date(value: str | datetime.date | datetime.datetime | None) -> datetime.date | None:
    """Convert Excel dates or acquisition years into dates.

    :param value: The value to convert.
    :return: datetime.date representation or None.
    :raises ValueError: If the value cannot be converted to a date.
    """
    if value is None or str(value).strip() == "":
        return None

    if isinstance(value, datetime.datetime):
        return value.date()

    if isinstance(value, datetime.date):
        return value

    value = str(value).strip()

    if value.isdigit() and len(value) == 4:
        year = int(value)

        if 1900 <= year <= 2100:
            return datetime.date(year, 1, 1)

    for date_format in (
        "%d.%m.%Y",
        "%d.%m.%y",
        "%Y-%m-%d",
    ):
        try:
            return datetime.datetime.strptime(
                value,
                date_format,
            ).date()
        except ValueError:
            continue

    raise ValueError(f"Invalid acquisition date: {value}")


# TODO: Privat funktion
def split_emails(value: str | None) -> list[str]:
    """Split semicolon-separated email addresses.

    :param value: The string containing email addresses.
    :return: List of normalized email addresses.
    """
    if not value:
        return []

    return list(dict.fromkeys(
        normalize_email(email)  # TODO: Kald funktion med parameter
        for email in str(value).split(";")
        if email.strip()
    ))


# TODO: Privat funktion
def split_names(value: str | None) -> list[str]:
    """Split names separated by 'og'.

    :param value: The string containing names.
    :return: List of individual names.
    """
    if not value:
        return []

    return [
        name.strip()
        for name in re.split(
            r"\s+og\s+",
            str(value).strip(),
            flags=re.IGNORECASE,
        )
        if name.strip()
    ]


# ============================================================
# DEPARTMENT MANAGEMENT
# ============================================================

# TODO: Privat funktion
def get_or_create_department(
    session: Session,
    profit_center_text: str,
) -> Department:
    """Find or create a department.

    :arg session: The database session.
    :arg profit_center_text: The profit center text of the department.
    :returns: The found or created Department instance.
    """
    department = session.execute(
        select(Department).where(
            Department.profit_center_text == profit_center_text,
        ),
    ).scalar_one_or_none()

    if department:
        department.is_active = True
        return department

    department = Department(
        profit_center_text=profit_center_text,
    )

    session.add(department)
    session.flush()

    return department


# ============================================================
# CONTACT PERSON MANAGEMENT
# ============================================================
# TODO: Privat funktion
def synchronize_contacts(
    session: Session,
    department: Department,
    names: list[str],
    emails: list[str],
) -> None:
    """Synchronize contacts for a department.

    :arg session: The database session.
    :arg department: The department instance.
    :arg names: List of contact person names.
    :arg emails: List of contact person emails.
    """
    for index, email in enumerate(emails):

        if index < len(names):
            name = names[index]
        elif len(names) == 1:
            name = names[0]
        else:
            name = email.split("@")[0]

        contact = get_or_create_contact_person(
            session=session,
            name=name,
            email=email,
        )

        link_contact_to_department(
            session=session,
            contact=contact,
            department=department,
        )


def get_or_create_contact_person(
    session: Session,
    name: str,
    email: str,
) -> ContactPerson:
    """Find or create a globally unique contact person.

    :arg session: The database session.
    :arg name: The name of the contact person.
    :arg email: The email of the contact person.
    :returns: The found or created ContactPerson instance.
    """
    email = normalize_email(email)  # TODO: Kald funktion med parameter

    contact = session.execute(
        select(ContactPerson).where(
            ContactPerson.email == email,
        ),
    ).scalar_one_or_none()

    if contact:
        contact.name = name
        contact.is_active = True
        return contact

    contact = ContactPerson(
        name=name,
        email=email,
    )

    session.add(contact)
    session.flush()

    return contact


def link_contact_to_department(
    session: Session,
    contact: ContactPerson,
    department: Department,
) -> None:
    """Create a many-to-many relationship if it does not exist.

    :arg session: The database session.
    :arg contact: The contact person instance.
    :arg department: The department instance.
    """
    existing = session.execute(
        select(DepartmentContact).where(
            DepartmentContact.department_id == department.id,
            DepartmentContact.contact_person_id == contact.id,
        ),
    ).scalar_one_or_none()

    if existing:
        existing.is_active = True
        return

    session.add(
        DepartmentContact(
            department_id=department.id,
            contact_person_id=contact.id,
            is_active=True,
        ),
    )


# ============================================================
# EXCEL READING
# ============================================================
def read_excel(file_path: str) -> list[dict]:
    """Read and validate the Excel file.

    :param file_path: Path to the Excel file.
    :return: List of dictionaries representing the rows.
    :raises FileNotFoundError: If the Excel file does not exist.
    :raises ValueError: If the Excel file is missing required headers or worksheet.
    """
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Excel file not found: {file_path}",
        )

    workbook = openpyxl.load_workbook(
        file_path,
        data_only=True,
        read_only=True,
    )

    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise ValueError(
                f"Worksheet '{SHEET_NAME}' not found.",
            )

        sheet = workbook[SHEET_NAME]

        header_row = next(
            sheet.iter_rows(
                min_row=1,
                max_row=1,
                values_only=True,
            ),
            None,
        )

        if not header_row:
            raise ValueError("Excel file has no headers.")

        headers = {
            str(value).strip(): index
            for index, value in enumerate(header_row)
            if value is not None
        }

        missing_headers = REQUIRED_HEADERS - set(headers)

        if missing_headers:
            raise ValueError(
                "Missing Excel columns: "
                + ", ".join(sorted(missing_headers)),
            )

        assets = []

        for row_number, row in enumerate(
            sheet.iter_rows(
                min_row=2,
                values_only=True,
            ),
            start=2,
        ):
            if not row:
                continue

            if row[0] is not None and str(row[0]).strip().lower() == "slut":
                break

            def get_value(header: str) -> str | float | None:
                index = headers[header]

                if index >= len(row):
                    return None

                return row[index]

            asset_number = normalize_asset_number(  # TODO: Kald funktion med parameter
                get_value("Anlægsnr."),
            )

            if not asset_number:
                continue

            assets.append({
                "asset_number": asset_number,
                "institution_type": clean_value(  # TODO: Kald funktion med parameter
                    get_value("Inst.type"),
                ),
                "category": clean_value(  # TODO: Kald funktion med parameter
                    get_value("Kategori"),
                ),
                "profit_center": clean_value(  # TODO: Kald funktion med parameter
                    get_value("Profitcenter"),
                ),
                "description": clean_value(  # TODO: Kald funktion med parameter
                    get_value("Betegnelse"),
                ),
                "supplementary_information": clean_value(  # TODO: Kald funktion med parameter
                    get_value("Supplerende oplysninger"),
                ),
                "book_value": parse_decimal(  # TODO: Kald funktion med parameter
                    get_value("Bogført værdi"),
                ),
                "emails": split_emails(  # TODO: Kald funktion med parameter
                    get_value("Ansvarlig mail"),
                ),
                "names": split_names(  # TODO: Kald funktion med parameter
                    get_value("Ansvarlig navn"),
                ),
                "acquisition_date": parse_date(  # TODO: Kald funktion med parameter
                    get_value("Ansk.dato"),
                ),
                "source_row": row_number,
            })

        return assets

    finally:
        workbook.close()


# TODO: Privat funktion
def normalize_email(email: str) -> str:
    """Normalize an email address.

    :param email: The email address to normalize.
    :return: Normalized email address.
    """
    return email.strip().lower()


# TODO: Privat funktion
def normalize_asset_number(value: str | float | None) -> str | None:
    """Normalize asset numbers without losing leading zeroes.

    :param value: The asset number to normalize.
    :return: Normalized asset number or None.
    """
    if value is None:
        return None

    if isinstance(value, float) and value.is_integer():
        value = int(value)

    return str(value).strip()
