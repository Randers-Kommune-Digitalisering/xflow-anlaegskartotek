"""Expose asset register HTTP endpoints through one blueprint."""

from flask import Blueprint, Response

from controllers.admin_controllers import (
    activate_annual_round,
    complete_annual_round,
    create_annual_round,
    pause_annual_round,
    preview_xflow_invitations,
    resume_annual_round,
    send_xflow_invitations,
    update_annual_round_dates,
)
from controllers.department_controllers import (
    add_department_contact,
    complete_round_department,
    list_round_departments,
    remove_department_contact,
    update_contact,
    update_round_department_handling_method,
)
from controllers.import_controllers import (
    activate_import,
    list_asset_imports,
    upload_asset_import,
)
from controllers.review_controllers import (
    download_approved_changes,
    list_reported_change_reviews,
    list_round_changes,
    create_manual_reported_change,
    review_reported_change,
    update_reported_change,

)
from controllers.submission_controllers import (
    confirm_report,
    count_unmatched_submissions,
    list_unmatched_submissions,
)
from controllers.xflow_controller import (
    list_annual_rounds,
    list_department_choices,
    receive_xflow_report,
)

api = Blueprint("xflow_anlaeg", __name__, url_prefix="/api")


@api.get("/annual-rounds")
def list_annual_rounds_endpoint() -> tuple[Response, int]:
    """Return annual rounds."""
    return list_annual_rounds()


@api.post("/annual-rounds")
def create_annual_round_endpoint() -> tuple[Response, int]:
    """Create a draft annual round."""
    return create_annual_round()


@api.patch("/annual-rounds/<int:annual_round_id>")
def update_annual_round_dates_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """Update an annual round's dates."""
    return update_annual_round_dates(annual_round_id=annual_round_id)


@api.post("/annual-rounds/<int:annual_round_id>/activate")
def activate_annual_round_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """Activate a configured draft annual round."""
    return activate_annual_round(annual_round_id=annual_round_id)


@api.post("/annual-rounds/<int:annual_round_id>/pause")
def pause_annual_round_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """Pause an active annual round."""
    return pause_annual_round(annual_round_id=annual_round_id)


@api.post("/annual-rounds/<int:annual_round_id>/resume")
def resume_annual_round_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """Resume a paused annual round."""
    return resume_annual_round(annual_round_id=annual_round_id)


@api.post("/annual-rounds/<int:annual_round_id>/complete")
def complete_annual_round_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """Complete an annual round."""
    return complete_annual_round(annual_round_id=annual_round_id)


@api.get("/annual-rounds/<int:annual_round_id>/departments")
def list_round_departments_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """List centers for an annual round."""
    return list_round_departments(annual_round_id=annual_round_id)


@api.post("/departments/<int:department_id>/contacts")
def add_department_contact_endpoint(
    department_id: int,
) -> tuple[Response, int]:
    """Add a contact to a department."""
    return add_department_contact(department_id=department_id)


@api.patch("/contacts/<int:contact_id>")
def update_contact_endpoint(contact_id: int) -> tuple[Response, int]:
    """Update a globally shared contact."""
    return update_contact(contact_id=contact_id)


@api.delete(
    "/departments/<int:department_id>/contacts/<int:contact_id>",
)
def remove_department_contact_endpoint(
    department_id: int,
    contact_id: int,
) -> tuple[Response, int]:
    """Remove a contact from one department."""
    return remove_department_contact(
        department_id=department_id,
        contact_id=contact_id,
    )


@api.patch(
    "/annual-rounds/<int:annual_round_id>/departments/"
    "<int:round_department_id>/handling-method",
)
def update_round_department_handling_method_endpoint(
    annual_round_id: int,
    round_department_id: int,
) -> tuple[Response, int]:
    """Update a center's handling method."""
    return update_round_department_handling_method(
        annual_round_id=annual_round_id,
        round_department_id=round_department_id,
    )


@api.post(
    "/annual-rounds/<int:annual_round_id>/departments/"
    "<int:round_department_id>/complete",
)
def complete_round_department_endpoint(
    annual_round_id: int,
    round_department_id: int,
) -> tuple[Response, int]:
    """Mark a department as completed."""
    return complete_round_department(
        annual_round_id=annual_round_id,
        round_department_id=round_department_id,
    )


@api.get("/xflow-reports/<int:report_id>/department-choices")
def list_department_choices_endpoint(report_id: int) -> tuple[Response, int]:
    """Return department choices for a report."""
    return list_department_choices(report_id=report_id)


@api.get("/annual-rounds/<int:annual_round_id>/unmatched-submissions")
def list_unmatched_submissions_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """List XFlow submissions that are awaiting department matching."""
    return list_unmatched_submissions(annual_round_id=annual_round_id)


@api.get(
    "/annual-rounds/<int:annual_round_id>/unmatched-submissions/count",
)
def count_unmatched_submissions_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """Count XFlow submissions awaiting department matching."""
    return count_unmatched_submissions(annual_round_id=annual_round_id)


@api.post("/xflow-anlaeg")
def receive_xflow_report_endpoint() -> tuple[Response, int]:
    """Receive an XFlow asset report."""
    return receive_xflow_report()


@api.post("/annual-rounds/<int:annual_round_id>/xflow-invitations")
def send_xflow_invitations_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """Send invitations for an annual round."""
    return send_xflow_invitations(annual_round_id=annual_round_id)


@api.get(
    "/annual-rounds/<int:annual_round_id>/xflow-invitations/preview",
)
def preview_xflow_invitations_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """Return a preview and the departments that will receive invitations."""
    return preview_xflow_invitations(annual_round_id=annual_round_id)


@api.post("/annual-rounds/<int:annual_round_id>/imports")
def upload_asset_import_endpoint(annual_round_id: int) -> tuple[Response, int]:
    """Upload an asset register."""
    return upload_asset_import(annual_round_id=annual_round_id)


@api.get("/annual-rounds/<int:annual_round_id>/imports")
def list_asset_imports_endpoint(annual_round_id: int) -> tuple[Response, int]:
    """List asset imports for an annual round."""
    return list_asset_imports(annual_round_id=annual_round_id)


@api.post(
    "/annual-rounds/<int:annual_round_id>/imports/<int:asset_import_id>/activate",
)
def activate_import_endpoint(
    annual_round_id: int,
    asset_import_id: int,
) -> tuple[Response, int]:
    """Activate a completed asset import."""
    return activate_import(
        annual_round_id=annual_round_id,
        asset_import_id=asset_import_id,
    )


@api.get("/annual-rounds/<int:annual_round_id>/reported-changes")
def list_round_changes_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """List reported changes for an annual round."""
    return list_round_changes(annual_round_id=annual_round_id)


@api.post("/annual-rounds/<int:annual_round_id>/reported-changes")
def create_manual_reported_change_endpoint(
    annual_round_id: int,
) -> tuple[Response, int]:
    """Create a manual reported change for a department in an annual round."""
    return create_manual_reported_change(annual_round_id=annual_round_id)


@api.patch(
        "/annual-rounds/<int:annual_round_id>/reported-changes/<int:change_id>",
)
def update_reported_change_endpoint(
    annual_round_id: int,
    change_id: int,
) -> tuple[Response, int]:
    """Update a reported change for a department in an annual round."""
    return update_reported_change(
        annual_round_id=annual_round_id,
        change_id=change_id,
    )


@api.post(
        "/annual-rounds/<int:annual_round_id>/reported-changes/"
        "<int:change_id>/review",
)
def review_reported_change_endpoint(
    annual_round_id: int,
    change_id: int,
) -> tuple[Response, int]:
    """Review a reported change for a department in an annual round."""
    return review_reported_change(
        annual_round_id=annual_round_id,
        change_id=change_id,
        )


@api.get(
        "/annual-rounds/<int:annual_round_id>/reported-changes/"
        "<int:change_id>/review",
)
def list_reported_change_reviews_endpoint(
    annual_round_id: int,
    change_id: int,
) -> tuple[Response, int]:
    """List review history for a reported change."""
    return list_reported_change_reviews(
        annual_round_id=annual_round_id,
        change_id=change_id,
    )


@api.get("/annual-rounds/<int:annual_round_id>/approved-changes.xlsx")
def download_approved_changes_endpoint(
    annual_round_id: int,
) -> Response | tuple[Response, int]:
    """Download approved changes for an annual round."""
    return download_approved_changes(annual_round_id=annual_round_id)


@api.post("/xflow-reports/<int:report_id>/confirm")
def confirm_report_endpoint(report_id: int) -> tuple[Response, int]:
    """Confirm an incoming XFlow report."""
    return confirm_report(report_id=report_id)
