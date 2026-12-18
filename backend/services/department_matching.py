"""Find departments available for an incoming report's annual round."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Department, IncomingXflowReport, RoundDepartment


def department_choices(
    session: Session,
    report_id: int,
) -> list[dict]:
    """Return selectable departments and mark an exact name suggestion."""
    report = session.get(IncomingXflowReport, report_id)
    if report is None:
        raise ValueError("Report not found")

    departments = department_choices_for_round(
        session=session,
        annual_round_id=report.annual_round_id,
    )
    return mark_suggested_departments(
        departments=departments,
        submitted_name=report.institution_name,
    )


def department_choices_for_round(
        session: Session,
        annual_round_id: int,
) -> list[dict]:
    """Return all departments available in an annual round."""
    rows = session.execute(
        select(RoundDepartment.id, Department.profit_center_text)
        .join(Department, RoundDepartment.department_id == Department.id)
        .where(RoundDepartment.annual_round_id == annual_round_id)
        .order_by(Department.profit_center_text),
    ).all()

    return [
        {
            "round_department_id": round_department_id,
            "name": name,
        }
        for round_department_id, name in rows
    ]


def mark_suggested_departments(
        departments: list[dict],
        submitted_name: str,
) -> list[dict]:
    """Mark a department whose normalized name exactly matches the submission."""
    normalized_name = " ".join(submitted_name.split()).casefold()
    return [
        {
            **department,
            "suggested": (
                " ".join(department["name"].split()).casefold()
                == normalized_name
            ),
        }
        for department in departments
    ]
