from controllers.department_controllers import _department_overview
from models import DepartmentStatus, RoundDepartment


def test_department_overview_counts_each_progress_stage() -> None:
    round_departments = [
        RoundDepartment(status=DepartmentStatus.PENDING),
        RoundDepartment(status=DepartmentStatus.SENT),
        RoundDepartment(status=DepartmentStatus.ANSWERED),
        RoundDepartment(status=DepartmentStatus.UNDER_REVIEW),
        RoundDepartment(status=DepartmentStatus.COMPLETED),
    ]

    assert _department_overview(round_departments) == {
        "total": 5,
        "completed": 1,
        "awaiting_approval": 2,
        "missing_submission": 2,
    }


def test_department_overview_handles_no_departments() -> None:
    assert _department_overview([]) == {
        "total": 0,
        "completed": 0,
        "awaiting_approval": 0,
        "missing_submission": 0,
    }
