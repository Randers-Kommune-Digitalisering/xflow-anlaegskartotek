"""Manage department handling methods for annual rounds."""

from flask import Response, jsonify, request
from sqlalchemy import select

from database import get_database_manager
from models import (
    AnnualRound,
    ContactPerson,
    Department,
    DepartmentContact,
    DepartmentStatus,
    HandlingMethod,
    ReportedChange,
    RoundDepartment,
    RoundStatus,
    Submission,
)


def list_round_departments(annual_round_id: int) -> tuple[Response, int]:
    """List departments and their handling method for an annual round.

    :param annual_round_id: ID of the annual round.
    :return: Tuple containing the response and HTTP status code.
    """
    with get_database_manager().get_session() as session:
        if session.get(AnnualRound, annual_round_id) is None:
            return jsonify({"error": "Annual round not found"}), 404

        rows = session.execute(
            select(RoundDepartment, Department.profit_center_text)
            .join(
                Department,
                Department.id == RoundDepartment.department_id,
            )
            .where(RoundDepartment.annual_round_id == annual_round_id)
            .order_by(Department.profit_center_text),
        ).all()

        department_ids = [
            round_department.department_id
            for round_department, _ in rows
        ]
        contacts_by_department = {
            department_id: []
            for department_id in department_ids
        }

        if department_ids:
            contact_rows = session.execute(
                select(
                    DepartmentContact.department_id,
                    ContactPerson.id,
                    ContactPerson.name,
                    ContactPerson.email,
                )
                .join(
                    ContactPerson,
                    ContactPerson.id == DepartmentContact.contact_person_id,
                )
                .where(
                    DepartmentContact.department_id.in_(department_ids),
                    DepartmentContact.is_active.is_(True),
                    ContactPerson.is_active.is_(True),
                )
                .order_by(
                    DepartmentContact.department_id,
                    ContactPerson.name,
                ),
            ).all()

            for (
                department_id,
                contact_id,
                contact_name,
                contact_email,
            ) in contact_rows:
                contacts_by_department[department_id].append({
                    "id": contact_id,
                    "name": contact_name,
                    "email": contact_email,
                })

        return jsonify({
            "departments": [
                {
                    "round_department_id": round_department.id,
                    "department_id": round_department.department_id,
                    "name": center_name,
                    "handling_method": round_department.handling_method.value,
                    "status": round_department.status.value,
                    "contacts": contacts_by_department[
                        round_department.department_id
                    ],
                }
                for round_department, center_name in rows
            ],
            "overview": _department_overview([
                round_department
                for round_department, _ in rows
            ]),
        }), 200


def complete_round_department(
        annual_round_id: int,
        round_department_id: int,
) -> tuple[Response, int]:
    """Mark a department with no reported changes as completed.

    :param annual_round_id: ID of the annual round.
    :param round_department_id: ID of the department's round participation.
    :return: Completion status and HTTP status code.
    """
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

        if round_department.status == DepartmentStatus.COMPLETED:
            return jsonify({
                "round_department_id": round_department.id,
                "status": round_department.status.value,
            }), 200

        has_reported_changes = session.scalar(
            select(ReportedChange.id)
            .join(Submission, ReportedChange.submission_id == Submission.id)
            .where(Submission.round_department_id == round_department.id)
            .limit(1),
        ) is not None

        can_complete = (
            round_department.status == DepartmentStatus.ANSWERED
            or round_department.handling_method == HandlingMethod.MEETING
        )
        if has_reported_changes or not can_complete:
            return jsonify({
                "error": (
                    "Only departments with no reported changes that have "
                    "received a response or are selected for a meeting can "
                    "be completed."
                ),
            }), 409

        round_department.status = DepartmentStatus.COMPLETED
        session.commit()

        return jsonify({
            "round_department_id": round_department.id,
            "status": round_department.status.value,
        }), 200


def update_round_department_handling_method(
        annual_round_id: int,
        round_department_id: int,
) -> tuple[Response, int]:
    """
    Update a center's handling method for an annual round.

    :param annual_round_id: ID of the annual round.
    :param round_department_id: ID of the round department.
    :return: Tuple containing the response and HTTP status code.
    """
    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object"}), 400

    method_value = payload.get("handling_method")
    if not isinstance(method_value, str):
        return jsonify({"error": "Missing handling_method"}), 400

    try:
        handling_method = HandlingMethod(method_value)
    except ValueError:
        return jsonify({"error": "Invalid handling_method"}), 400

    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.status == RoundStatus.COMPLETED:
            return jsonify({
                "error": "Completed annual rounds cannot be changed",
            }), 409

        round_department = session.get(RoundDepartment, round_department_id)

        if (
            round_department is None
            or round_department.annual_round_id != annual_round_id
        ):
            return jsonify({"error": "Center not found for annual round"}), 404

        round_department.handling_method = handling_method
        session.commit()

        return jsonify({
            "round_department_id": round_department.id,
            "handling_method": round_department.handling_method.value,
        }), 200


def add_department_contact(department_id: int) -> tuple[Response, int]:
    """Create or reactivate a contact and associate it with a department.

    :param department_id: ID of the department receiving the contact.
    :return: Contact data and the HTTP status code.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object"}), 400

    try:
        name = _clean_contact_name(payload.get("name"))
        email = _clean_contact_email(payload.get("email"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    with get_database_manager().get_session() as session:
        department = session.get(Department, department_id)
        if department is None:
            return jsonify({"error": "Department not found"}), 404

        contact = session.execute(
            select(ContactPerson).where(ContactPerson.email == email),
        ).scalar_one_or_none()

        if contact is None:
            contact = ContactPerson(
                name=name,
                email=email,
                is_active=True,
            )
            session.add(contact)
            session.flush()
            session.add(
                DepartmentContact(
                    department_id=department_id,
                    contact_person_id=contact.id,
                    is_active=True,
                ),
            )
            status_code = 201
        else:
            association = session.execute(
                select(DepartmentContact).where(
                    DepartmentContact.department_id == department_id,
                    DepartmentContact.contact_person_id == contact.id,
                ),
            ).scalar_one_or_none()

            if association is not None and association.is_active:
                return jsonify({
                    "error": "Contact is already active for this department",
                }), 409

            contact.is_active = True
            if association is None:
                session.add(
                    DepartmentContact(
                        department_id=department_id,
                        contact_person_id=contact.id,
                        is_active=True,
                    ),
                )
            else:
                association.is_active = True

            status_code = 200

        session.commit()
        return jsonify({
            "contact": {
                "id": contact.id,
                "name": contact.name,
                "email": contact.email,
            },
            "created": status_code == 201,
        }), status_code


def update_contact(contact_id: int) -> tuple[Response, int]:
    """Update a contact's globally shared name and email address.

    :param contact_id: ID of the contact to update.
    :return: Updated contact data and the HTTP status code.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object"}), 400

    if "name" not in payload and "email" not in payload:
        return jsonify({"error": "Provide a name or email to update"}), 400

    with get_database_manager().get_session() as session:
        contact = session.get(ContactPerson, contact_id)
        if contact is None or not contact.is_active:
            return jsonify({"error": "Contact not found"}), 404

        try:
            if "name" in payload:
                contact.name = _clean_contact_name(payload["name"])

            if "email" in payload:
                email = _clean_contact_email(payload["email"])
                duplicate = session.execute(
                    select(ContactPerson.id).where(
                        ContactPerson.email == email,
                        ContactPerson.id != contact_id,
                    ),
                ).scalar_one_or_none()
                if duplicate is not None:
                    return jsonify({
                        "error": "Email address is already used by another contact",
                    }), 409

                contact.email = email
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        session.commit()
        return jsonify({
            "contact": {
                "id": contact.id,
                "name": contact.name,
                "email": contact.email,
            },
        }), 200


def remove_department_contact(
        department_id: int,
        contact_id: int,
) -> tuple[Response, int]:
    """Deactivate a contact's association with one department only.

    :param department_id: ID of the department to unlink from.
    :param contact_id: ID of the contact to unlink.
    :return: Confirmation and the HTTP status code.
    """
    with get_database_manager().get_session() as session:
        association = session.execute(
            select(DepartmentContact).where(
                DepartmentContact.department_id == department_id,
                DepartmentContact.contact_person_id == contact_id,
                DepartmentContact.is_active.is_(True),
            ),
        ).scalar_one_or_none()

        if association is None:
            return jsonify({
                "error": "Active contact association not found",
            }), 404

        association.is_active = False
        session.commit()
        return jsonify({"removed": True}), 200


def _clean_contact_name(value: object) -> str:
    """Validate and normalize a contact name."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Name is required")

    name = value.strip()
    if len(name) > 150:
        raise ValueError("Name must be at most 150 characters")

    return name


def _clean_contact_email(value: object) -> str:
    """Validate and normalize a contact email address."""
    if not isinstance(value, str):
        raise ValueError("Email address is required")

    email = value.strip().lower()
    local_part, separator, domain = email.partition("@")
    if (
        not separator
        or not local_part
        or not domain
        or "@" in domain
        or any(character.isspace() for character in email)
    ):
        raise ValueError("Enter a valid email address")

    if len(email) > 255:
        raise ValueError("Email address must be at most 255 characters")

    return email


def _department_overview(
        round_departments: list[RoundDepartment],
) -> dict[str, int]:
    """Count departments by their progress through an annual round.

    :param round_departments: Departments participating in the round.
    :return: Department counts for the round overview.
    """
    return {
        "total": len(round_departments),
        "completed": sum(
            department.status == DepartmentStatus.COMPLETED
            for department in round_departments
        ),
        "awaiting_approval": sum(
            department.status in (
                DepartmentStatus.ANSWERED,
                DepartmentStatus.UNDER_REVIEW,
            )
            for department in round_departments
        ),
        "missing_submission": sum(
            department.status in (
                DepartmentStatus.PENDING,
                DepartmentStatus.SENT,
            )
            for department in round_departments
        ),
    }
