from controllers.department_controllers import _department_overview
from controllers.review_controllers import _department_review_status
from models import (
    ApprovalStatus,
    DepartmentStatus,
    RoundDepartment,
)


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


def test_department_is_completed_when_all_changes_are_decided() -> None:
    """Treat both approved and rejected changes as resolved."""
    assert _department_review_status([
        ApprovalStatus.APPROVED,
        ApprovalStatus.REJECTED,
    ]) == DepartmentStatus.COMPLETED


def test_department_awaits_approval_for_pending_or_clarification() -> None:
    """Keep the department open while any change needs a decision."""
    for unresolved_status in (
        ApprovalStatus.PENDING,
        ApprovalStatus.NEEDS_CLARIFICATION,
    ):
        assert _department_review_status([
            ApprovalStatus.APPROVED,
            unresolved_status,
        ]) == DepartmentStatus.UNDER_REVIEW


def test_department_without_changes_remains_answered() -> None:
    """Do not complete a response with no change decisions automatically."""
    assert _department_review_status([]) == DepartmentStatus.ANSWERED
