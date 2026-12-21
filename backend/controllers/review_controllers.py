"""Handle downloading approved change reports."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Response, jsonify, request
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_database_manager
from models import (
    AnnualRound,
    ApprovalStatus,
    ChangeReview,
    ChangeType,
    Department,
    DepartmentStatus,
    ReportedChange,
    RoundDepartment,
    RoundStatus,
    Submission,
    SubmissionSource,
)
from services.excel_service import create_approved_changes_excel

EXCEL_MIMETYPE = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)


def list_reported_change_reviews(
        annual_round_id: int,
        change_id: int,
) -> tuple[Response, int]:
    """
    List saved review history for a reported change.

    :param annual_round_id: The ID of the annual round.
    :param change_id: The ID of the reported change.
    :return: A tuple containing the response and the HTTP status code.
    """
    with get_database_manager().get_session() as session:
        statement = (
            select(ReportedChange.id)
            .join(Submission, ReportedChange.submission_id == Submission.id)
            .join(
                RoundDepartment,
                Submission.round_department_id == RoundDepartment.id,
            )
            .where(
                ReportedChange.id == change_id,
                RoundDepartment.annual_round_id == annual_round_id,
            )
        )
        if session.scalar(statement) is None:
            return jsonify({"error": "Reported change not found"}), 404

        reviews = session.scalars(
            select(ChangeReview)
            .where(ChangeReview.reported_change_id == change_id)
            .order_by(ChangeReview.created_at, ChangeReview.id),
        ).all()

        return jsonify({
            "reviews": [
                {
                    "previous_status": review.previous_status.value,
                    "new_status": review.new_status.value,
                    "comment": review.comment,
                    "previous_values": review.previous_values,
                    "new_values": review.new_values,
                    "created_at": review.created_at.isoformat(),
                } for review in reviews
            ],
        }), 200


def list_round_changes(
        annual_round_id: int,
) -> tuple[Response, int]:
    """List all reported changes for an annual round."""
    with get_database_manager().get_session() as session:
        if session.get(AnnualRound, annual_round_id) is None:
            return jsonify({"error": "Annual round not found"}), 404

        statement = (
            select(ReportedChange, Submission, RoundDepartment, Department)
            .join(
                Submission,
                ReportedChange.submission_id == Submission.id,
            )
            .join(
                RoundDepartment,
                Submission.round_department_id == RoundDepartment.id,
            )
            .join(
                Department,
                RoundDepartment.department_id == Department.id,
            )
            .where(RoundDepartment.annual_round_id == annual_round_id)
            .order_by(Department.profit_center_text, ReportedChange.id)
        )

        rows = session.execute(statement).all()

        changes = [
            {
                "id": change.id,
                "submission_id": submission.id,
                "round_department_id": round_department.id,
                "department": department.profit_center_text,
                "contact_name": submission.contact_name,
                "contact_phone": submission.contact_phone,
                "source": submission.source.value,
                "change_type": change.change_type.value,
                "description": change.description,
                "voucher_number": change.voucher_number,
                "change_date": (
                    change.change_date.isoformat()
                    if change.change_date
                    else None
                ),
                "amount": (
                    str(change.amount)
                    if change.amount is not None
                    else None
                ),
                "notes": change.notes,
                "approval_status": change.approval_status.value,
            }
            for change, submission, round_department, department in rows
        ]

        return jsonify({"changes": changes}), 200


def download_approved_changes(
    annual_round_id: int,
) -> Response | tuple[Response, int]:
    """Download the approved changes Excel file for a given annual round."""
    with get_database_manager().get_session() as session:
        if session.get(AnnualRound, annual_round_id) is None:
            return jsonify({"error": "Annual round not found"}), 404

        try:
            excel_bytes = create_approved_changes_excel(
                session=session,
                annual_round_id=annual_round_id,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 422

    return Response(
        excel_bytes,
        mimetype=EXCEL_MIMETYPE,
        headers={
            "Content-Disposition": (
                f'attachment; filename="godkendte-aendringer-'
                f'{annual_round_id}.xlsx"'
            ),
        },
    )


def create_manual_reported_change(annual_round_id: int) -> tuple[Response, int]:
    """Create a manual change for a department in an annual round.

    :param annual_round_id: The ID of the annual round.
    :return: A tuple containing the response and the status code.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object"}), 400

    round_department_id = payload.get("round_department_id")
    if (
        isinstance(round_department_id, bool)
        or not isinstance(round_department_id, int)
    ):
        return jsonify({"error": "Invalid round_department_id"}), 400

    try:
        values = _change_values(payload)
        contact_values = _submission_contact_values(payload)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.status == RoundStatus.COMPLETED:
            return jsonify({
                "error": "Completed annual rounds cannot be changed",
            }), 409

        round_department = session.get(
            RoundDepartment, round_department_id, with_for_update=True,
        )
        if (
            round_department is None
            or round_department.annual_round_id != annual_round_id
        ):
            return jsonify({"error": "Department not found in this round"}), 404

        submission = Submission(
            round_department_id=round_department_id,
            source=SubmissionSource.MANUAL,
            **contact_values,
            reported_changes=[ReportedChange(**values)],
        )
        session.add(submission)
        session.flush()
        _set_department_review_status(
            session=session,
            round_department=round_department,
        )
        session.commit()

        return jsonify({
            "submission_id": submission.id,
            "approval_status": ApprovalStatus.PENDING.value,
        }), 201


def update_reported_change(
        annual_round_id: int,
        change_id: int,
) -> tuple[Response, int]:
    """Update a reported change and require approval again.

    :param annual_round_id: The ID of the annual round.
    :param change_id: The ID of the reported change to update.
    :return: A tuple containing the response and the status code.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON payload"}), 400

    try:
        values = _change_values(payload)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.status == RoundStatus.COMPLETED:
            return jsonify({
                "error": "Completed annual rounds cannot be changed",
            }), 409

        round_department = _lock_change_department(
            session=session,
            annual_round_id=annual_round_id,
            change_id=change_id,
        )
        if round_department is None:
            return jsonify({"error": "Reported change not found"}), 404

        change = session.get(ReportedChange, change_id)
        previous_status = change.approval_status
        previous_values = _change_snapshot(change)

        for field, value in values.items():
            setattr(change, field, value)

        change.approval_status = ApprovalStatus.PENDING
        new_values = _change_snapshot(change)

        session.add(ChangeReview(
            reported_change_id=change.id,
            previous_status=previous_status,
            new_status=ApprovalStatus.PENDING,
            comment="Rækken blev rettet.",
            previous_values=previous_values,
            new_values=new_values,
        ))
        _set_department_review_status(
            session=session,
            round_department=round_department,
        )
        session.commit()

        return jsonify({
            "id": change.id,
            "approval_status": change.approval_status.value,
        }), 200


def review_reported_change(
        annual_round_id: int,
        change_id: int,
) -> tuple[Response, int]:
    """
    Update a reported change's review status and save its history.

    :param annual_round_id: The ID of the annual round.
    :param change_id: The ID of the reported change.
    :return: A tuple containing the response and the HTTP status code.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object"}), 400

    try:
        new_status = ApprovalStatus(payload.get("status"))
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid review status"}), 400

    if new_status == ApprovalStatus.PENDING:
        return jsonify({"error": "Review status cannot be pending"}), 400

    comment = payload.get("comment")
    if comment is not None and not isinstance(comment, str):
        return jsonify({"error": "Comment must be a string"}), 400

    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.status == RoundStatus.COMPLETED:
            return jsonify({
                "error": "Completed annual rounds cannot be changed",
            }), 409

        round_department = _lock_change_department(
            session=session,
            annual_round_id=annual_round_id,
            change_id=change_id,
        )
        if round_department is None:
            return jsonify({"error": "Reported change not found"}), 404

        change = session.get(ReportedChange, change_id)
        previous_status = change.approval_status
        change.approval_status = new_status
        session.add(ChangeReview(
            reported_change_id=change.id,
            previous_status=previous_status,
            new_status=new_status,
            comment=comment.strip() if comment and comment.strip() else None,
        ))
        _set_department_review_status(
            session=session,
            round_department=round_department,
        )
        session.commit()

        return jsonify({
            "id": change.id,
            "approval_status": change.approval_status.value,
        }), 200


def _lock_change_department(
        session: Session,
        annual_round_id: int,
        change_id: int,
) -> RoundDepartment | None:
    """Lock the parent department before loading or changing a reported change."""
    return session.scalar(
        select(RoundDepartment)
        .join(Submission, Submission.round_department_id == RoundDepartment.id)
        .join(ReportedChange, ReportedChange.submission_id == Submission.id)
        .where(
            ReportedChange.id == change_id,
            RoundDepartment.annual_round_id == annual_round_id,
        )
        .with_for_update(of=RoundDepartment),
    )


def _change_snapshot(change: ReportedChange) -> dict[str, str | None]:
    """
    Return editable change fields in a JSON-serializable format.

    :param change: The reported change to snapshot.
    :return: A dictionary of editable change fields.
    """
    return {
        "change_type": change.change_type.value,
        "description": change.description,
        "voucher_number": change.voucher_number,
        "change_date": (
            change.change_date.isoformat()
            if change.change_date
            else None
        ),
        "amount": str(change.amount) if change.amount is not None else None,
        "notes": change.notes,
    }


def _set_department_review_status(
        session: Session,
        round_department: RoundDepartment,
) -> None:
    """Recalculate a department's review status from all its reported changes.

    :param session: The active database session.
    :param round_department: Department participation in the annual round.
    """
    approval_statuses = session.scalars(
        select(ReportedChange.approval_status)
        .join(Submission, ReportedChange.submission_id == Submission.id)
        .where(
            Submission.round_department_id == round_department.id,
        ),
    ).all()
    round_department.status = _department_review_status(approval_statuses)


def _department_review_status(
        approval_statuses: Sequence[ApprovalStatus],
) -> DepartmentStatus:
    """Return the department status implied by its reported-change reviews.

    :param approval_statuses: Review statuses for all changes in the round.
    :return: Completed only when every change has been approved or rejected.
    """
    if approval_statuses and all(
        status in (
            ApprovalStatus.APPROVED,
            ApprovalStatus.REJECTED,
        )
        for status in approval_statuses
    ):
        return DepartmentStatus.COMPLETED

    if approval_statuses:
        return DepartmentStatus.UNDER_REVIEW

    return DepartmentStatus.ANSWERED


def _change_values(payload: object) -> dict:
    """Validate form data and convert it to ReportedChange fields.

    :param payload: The input data to validate and convert.
    :return: A dictionary of ReportedChange fields.
    :raises ValueError: If any of the fields are invalid.
    """
    if not isinstance(payload, dict):
        raise ValueError("Expected JSON object")

    try:
        change_type = ChangeType(payload.get("change_type"))
    except (ValueError, TypeError):
        raise ValueError("Invalid change_type") from None

    description = payload.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("Description is required")

    category = payload.get("category")
    if change_type in (
        ChangeType.LEASE_AGREEMENT,
        ChangeType.LEASE_TERMINATION,
    ):
        category = "Leasing"
    elif change_type == ChangeType.IMPROVEMENT:
        category = "Ejendom"
    elif category not in ("Ejendom", "Teknisk anlæg", "Inventar"):
        raise ValueError("Invalid category")

    voucher_number = payload.get("voucher_number")
    if voucher_number is not None:
        if not isinstance(voucher_number, str) or len(voucher_number) > 100:
            raise ValueError("Invalid voucher number (max 100 characters)")

        voucher_number = voucher_number.strip() or None

    raw_date = payload.get("change_date")
    if raw_date in (None, ""):
        change_date = None
    elif isinstance(raw_date, str):
        try:
            change_date = date.fromisoformat(raw_date)
        except ValueError:
            raise ValueError("Date must be in ISO format (YYYY-MM-DD)") from None
    else:
        raise ValueError("Invalid date")

    raw_amount = payload.get("amount")
    if raw_amount in (None, ""):
        amount = None
    else:
        if isinstance(raw_amount, bool):
            raise ValueError("Invalid amount")

        try:
            amount = Decimal(str(raw_amount))
        except InvalidOperation:
            raise ValueError("Invalid amount") from None

        if (
            not amount.is_finite()
            or amount < 0
            or amount >= Decimal("1000000000000")
            or amount != amount.quantize(Decimal("0.01"))
        ):
            raise ValueError("Amount must be a positive number with at most two decimals")

    notes = payload.get("notes", "")
    if not isinstance(notes, str):
        raise ValueError("Notes must be a string")

    return {
        "change_type": change_type,
        "description": description.strip(),
        "voucher_number": voucher_number,
        "change_date": change_date,
        "amount": amount,
        # Excel export uses first line to find the category.
        "notes": f"{category}\n{notes.strip()}".strip(),
    }


def _submission_contact_values(
        payload: dict[str, object],
) -> dict[str, str | None]:
    """Validate optional contact details for a manual submission.

    :param payload: The manual submission payload.
    :return: Cleaned contact name and phone number.
    :raises ValueError: If a contact value has an invalid type or length.
    """
    contact_values: dict[str, str | None] = {}
    for field, max_length in (
        ("contact_name", 150),
        ("contact_phone", 50),
    ):
        value = payload.get(field)
        if value is not None and not isinstance(value, str):
            raise ValueError(f"{field} must be a string")

        cleaned_value = value.strip() if value is not None else None
        cleaned_value = cleaned_value or None
        if cleaned_value and len(cleaned_value) > max_length:
            raise ValueError(f"{field} must be at most {max_length} characters")

        contact_values[field] = cleaned_value

    return contact_values
