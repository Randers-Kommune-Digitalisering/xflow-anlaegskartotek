"""Find departments available for an incoming report's annual round."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Department, IncomingXflowReport, RoundDepartment


def department_choices(
    session: Session,
    report_id: int,
) -> list[dict]:
    """Return selectable departments and mark an exact name suggestion."""
    report = session.get(IncomingXflowReport, report_id)
    if report is None:
        raise ValueError("Report not found")

    rows = session.execute(
        select(RoundDepartment.id, Department.profit_center_text)
        .join(Department, RoundDepartment.department_id == Department.id)
        .where(RoundDepartment.annual_round_id == report.annual_round_id)
        .order_by(Department.profit_center_text),
    ).all()

    submitted_name = " ".join(report.institution_name.split()).casefold()

    return [
        {
            "round_department_id": round_department_id,
            "name": name,
            "suggested": " ".join(name.split()).casefold() == submitted_name,
        }
        for round_department_id, name in rows
    ]
