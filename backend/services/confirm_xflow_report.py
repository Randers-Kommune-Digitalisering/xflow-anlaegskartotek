"""Confirm an incoming XFlow report for a submission."""

import datetime
import re
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import (
    ChangeType,
    DepartmentStatus,
    IncomingXflowReport,
    ReportedChange,
    RoundDepartment,
    Submission,
    SubmissionSource,
    SubmissionStatus,
)


# Section, list name, type, accepted field prefixes, category.
_CHANGE_FIELDS = (
    (
        "grunde_og_bygninger", "nyanskaffet_ejendom",
        ChangeType.ACQUISITION,
        ("anskaffet_e_",), "Ejendom",
    ),
    (
        "grunde_og_bygninger", "nyafhaendet_ejendom",
        ChangeType.DISPOSAL,
        ("afhaendet_e_",), "Ejendom",
    ),
    (
        "grunde_og_bygninger", "forbedringer",
        ChangeType.IMPROVEMENT,
        ("forbedring_",), "Ejendom",
    ),
    (
        "tekniske_anlaeg", "nyanskaffet_anlaeg",
        ChangeType.ACQUISITION,
        ("anskaffet_a_",), "Teknisk anlæg",
    ),
    (
        "tekniske_anlaeg", "nyafhaendet_anlaeg",
        ChangeType.DISPOSAL,
        ("afhaendet_a_",), "Teknisk anlæg",
    ),
    (
        "inventar", "nyanskaffet_inventar",
        ChangeType.ACQUISITION,
        ("anskaffet_i_",), "Inventar",
    ),
    (
        "inventar", "nyafhaendet_inventar",
        ChangeType.DISPOSAL,
        ("afhaendet_i_",), "Inventar",
    ),
    (
        "leasingaftaler", "indgaaede_leasingaftaler",
        ChangeType.LEASE_AGREEMENT,
        ("indgaaet_",), "Leasing",
    ),
    (
        "leasingaftaler", "opsagte_leasingaftaler",
        ChangeType.LEASE_TERMINATION,
        ("opsagt_",), "Leasing",
    ),
)


def confirm_xflow_report(
        session: Session,
        report_id: int,
        round_department_id: int,
) -> Submission:
    """Attach a report and all its changes to a selected department.

    :param session: Session owned by the caller.
    :param report_id: Incoming XFlow report ID.
    :param round_department_id: Employee-selected department in the round
    :return: created submission.
    :raises ValueError: if report or department cannot be confirmed.
    """
    report = session.execute(
        select(IncomingXflowReport)
        .where(IncomingXflowReport.id == report_id)
        .with_for_update(),
    ).scalar_one_or_none()

    if report is None:
        raise ValueError("Report not found")

    if report.submission_id is not None:
        raise ValueError("Report has already been confirmed")

    round_department = session.execute(
        select(RoundDepartment)
        .where(
            RoundDepartment.id == round_department_id,
            RoundDepartment.annual_round_id == report.annual_round_id,
        )
        .with_for_update(),
    ).scalar_one_or_none()

    if round_department is None:
        raise ValueError("Department does not belong to this annual round")

    # Validate all rows before creating any submission or change.
    changes = _make_changes(report_data=report.report_data)

    submission = Submission(
        round_department_id=round_department.id,
        source=SubmissionSource.XFLOW,
        status=SubmissionStatus.RECEIVED,
        xflow_reference=f"incoming:{report.id}",
        received_at=report.received_at,
        contact_name=report.contact_name,
        contact_phone=report.contact_phone,
        reported_changes=changes,
    )

    session.add(submission)
    session.flush()

    report.round_department_id = round_department.id
    report.submission_id = submission.id

    round_department.status = DepartmentStatus.ANSWERED

    round_department.answered_at = datetime.datetime.now(
        datetime.timezone.utc,
    )

    session.flush()
    return submission


def _date(row: dict, key: str) -> datetime.date | None:
    """
    Parse a date from a row.

    :param row: Dictionary containing the row data.
    :param key: Key to extract the date from
    :return: Parsed date or None if not available.
    :raises ValueError: if the date format is invalid.
    """
    value = _text(row, key)
    if value is None:
        return None

    for date_format in ("%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(value, date_format).date()
        except ValueError:
            continue

    raise ValueError(f"Invalid {key}")


def _amount(row: dict, key: str) -> Decimal | None:
    """
    Parse an asset amount price from a row.

    :param row: Dictionary containing the row data.
    :param key: Key to extract the amount from.
    :return: Parsed amount as Decimal or None if not available.
    :raises ValueError: if the amount format is invalid.
    """
    raw = row.get(key)
    if raw is None or raw == "":
        return None

    if isinstance(raw, bool) or not isinstance(raw, (str, int, float)):
        raise ValueError(f"Invalid {key}")

    value = str(raw).strip()

    if isinstance(raw, str):
        # Accept examples like 32500, 32.500 and 32.500,50
        if not re.fullmatch(
            r"(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d{1,2})?",
            value,
        ):
            raise ValueError(f"Invalid {key}")

        value = value.replace(".", "").replace(",", ".")

    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid {key}") from exc

    if (
        not amount.is_finite()
        or amount < 0
        or amount >= Decimal("1000000000000")
        or amount != amount.quantize(Decimal("0.01"))
    ):
        raise ValueError(f"Invalid {key}")

    return amount


def _make_changes(report_data: dict) -> list[ReportedChange]:
    """
    Generate a list of reported changes from the report data.

    :param report_data: Dictionary containing the report data.
    :return: List of ReportedChange objects.
    :raises ValueError: If the report data format is invalid.
    """
    if not isinstance(report_data, dict):
        raise ValueError("Invalid report data")

    changes = []

    for section_name, list_name, change_type, prefixes, category in _CHANGE_FIELDS:
        section = report_data.get(section_name)
        if not isinstance(section, dict):
            raise ValueError(f"Invalid section: {section_name}")

        rows = section.get(list_name)
        if not isinstance(rows, list):
            raise ValueError(f"Invalid {section_name}.{list_name}")

        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"Invalid row in {section_name}.{list_name}")

            prefix = _prefix(row=row, prefixes=prefixes)
            is_lease = section_name == "leasingaftaler"
            notes = [category]

            if is_lease:
                remark = _text(row=row, key=f"{prefix}bemaerkninger")
                if remark:
                    notes.append(remark)
            elif section_name in ("tekniske_anlaeg", "inventar"):
                year = _text(row=row, key=f"{prefix}aargang")
                if year:
                    notes.append(f"Årgang: {year}")

            changes.append(
                ReportedChange(
                    change_type=change_type,
                    description=_text(
                        row=row,
                        key=f"{prefix}beskrivelse",
                        required=True,
                    ),
                    voucher_number=(
                        None if is_lease
                        else _text(
                            row=row,
                            key=f"{prefix}bilagsnr",
                            max_length=100,
                        )
                    ),
                    change_date=(
                        None if is_lease
                        else _date(row=row, key=f"{prefix}dato")
                    ),
                    amount=(
                        None if is_lease
                        else _amount(row=row, key=f"{prefix}pris")
                    ),
                    notes="\n".join(notes),
                ),
            )

    return changes


def _prefix(row: dict, prefixes: tuple[str, ...]) -> str:
    """
    Determine the prefix for the given row based on the provided prefixes.

    :param row: The row dictionary to determine the prefix from.
    :param prefixes: A tuple of possible prefixes to check against the row.
    :returns: The matching prefix.
    :raises ValueError: If no matching prefix is found or if multiple matches are found.
    """
    matches = [
        prefix for prefix in prefixes
        if _text(row, f"{prefix}beskrivelse")
    ]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous change description")

    return matches[0]


def _text(
        row: dict,
        key: str,
        *,
        required: bool = False,
        max_length: int | None = None,
) -> str | None:
    """
    Retrieve and validate a text value from the given row.

    :param row: The row dictionary to retrieve the value from.
    :param key: The key to look up in the row.
    :param required: Whether the value is required or not.
    :param max_length: The maximum allowed length for the value.
    :returns: The validated text value, or None if not required and not present.
    :raises ValueError: If the value is required but missing,
    or if the value exceeds the maximum allowed length.

    """
    value = row.get(key)

    if value is None or value == "":
        if required:
            raise ValueError(f"Missing: {key}")

        return None

    if not isinstance(value, str):
        raise ValueError(f"Invalid {key}")

    result = value.strip()
    if required and not result:
        raise ValueError(f"Missing: {key}")

    if max_length is not None and len(result) > max_length:
        raise ValueError(f"{key} is too long")

    return result or None
