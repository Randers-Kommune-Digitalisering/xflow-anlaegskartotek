
"""SQLAlchemy models for annual asset register maintenance."""

import enum
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()


def _new_uuid() -> str:
    return str(uuid.uuid4())


# ============================================================
# ENUMS
# ============================================================

class RoundStatus(str, enum.Enum):
    """Status of an annual maintenance round."""

    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"


RoundStatusType = Enum(
    RoundStatus,
    name="round_status",
    native_enum=False,
    create_constraint=True,
    length=32,
    values_callable=lambda members: [member.value for member in members],
)


class HandlingMethod(str, enum.Enum):
    """Submission method; MANUAL means method has not been chosen yet."""

    XFLOW = "xflow"
    MEETING = "meeting"
    MANUAL = "manual"


HandlingMethodType = Enum(
    HandlingMethod,
    name="handling_method",
    native_enum=False,
    create_constraint=True,
    length=32,
    values_callable=lambda members: [member.value for member in members],
)


class DepartmentStatus(str, enum.Enum):
    """Participation status of a department."""

    PENDING = "pending"
    SENT = "sent"
    ANSWERED = "answered"
    UNDER_REVIEW = "under_review"
    COMPLETED = "completed"


DepartmentStatusType = Enum(
    DepartmentStatus,
    name="department_status",
    native_enum=False,
    create_constraint=True,
    length=32,
    values_callable=lambda members: [member.value for member in members],
)


class ImportStatus(str, enum.Enum):
    """Status of an Excel import."""

    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


ImportStatusType = Enum(
    ImportStatus,
    name="import_status",
    native_enum=False,
    create_constraint=True,
    length=32,
    values_callable=lambda members: [member.value for member in members],
)


class SubmissionSource(str, enum.Enum):
    """Origin of a submission."""

    XFLOW = "xflow"
    MEETING = "meeting"
    MANUAL = "manual"


SubmissionSourceType = Enum(
    SubmissionSource,
    name="submission_source",
    native_enum=False,
    create_constraint=True,
    length=32,
    values_callable=lambda members: [member.value for member in members],
)


class SubmissionStatus(str, enum.Enum):
    """Processing status of a submission."""

    RECEIVED = "received"
    UNDER_REVIEW = "under_review"
    PROCESSED = "processed"


SubmissionStatusType = Enum(
    SubmissionStatus,
    name="submission_status",
    native_enum=False,
    create_constraint=True,
    length=32,
    values_callable=lambda members: [member.value for member in members],
)


class ChangeType(str, enum.Enum):
    """Types of changes that can be reported."""

    ACQUISITION = "acquisition"
    DISPOSAL = "disposal"
    IMPROVEMENT = "improvement"
    LEASE_AGREEMENT = "lease_agreement"
    LEASE_TERMINATION = "lease_termination"


ChangeTypeType = Enum(
    ChangeType,
    name="change_type",
    native_enum=False,
    create_constraint=True,
    length=32,
    values_callable=lambda members: [member.value for member in members],
)


class ApprovalStatus(str, enum.Enum):
    """Review status of an individual reported change."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_CLARIFICATION = "needs_clarification"


ApprovalStatusType = Enum(
    ApprovalStatus,
    native_enum=False,
    create_constraint=False,
    length=32,
    values_callable=lambda members: [member.value for member in members],
)


class EmailType(str, enum.Enum):
    """Types of outgoing emails."""

    INVITATION = "invitation"
    REMINDER = "reminder"
    OTHER = "other"


EmailTypeType = Enum(
    EmailType,
    name="email_type",
    native_enum=False,
    create_constraint=True,
    length=32,
    values_callable=lambda members: [member.value for member in members],
)


class EmailStatus(str, enum.Enum):
    """Delivery status of an email."""

    CREATED = "created"
    SENT = "sent"
    FAILED = "failed"


EmailStatusType = Enum(
    EmailStatus,
    name="email_status",
    native_enum=False,
    create_constraint=True,
    length=32,
    values_callable=lambda members: [member.value for member in members],
)

# ============================================================
# 1. USER
# ============================================================


class User(Base):
    """Application user."""

    __tablename__ = "user"

    id = Column(Integer, primary_key=True)

    username = Column(String(100), nullable=False, unique=True)

    name = Column(String(150), nullable=False)

    email = Column(String(255))

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    reviews = relationship(
        "ChangeReview",
        back_populates="user",
    )


# ============================================================
# 2. DEPARTMENT
# ============================================================

class Department(Base):
    """A decentralized organizational unit."""

    __tablename__ = "department"

    id = Column(Integer, primary_key=True)

    profit_center_text = Column(
        String(200),
        nullable=False,
        unique=True,
    )

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    contacts = relationship(
        "DepartmentContact",
        back_populates="department",
        cascade="all, delete-orphan",
    )

    round_departments = relationship(
        "RoundDepartment",
        back_populates="department",
    )

    imported_assets = relationship(
        "ImportedAsset",
        back_populates="department",
    )


# ============================================================
# 3. CONTACT PERSON
# ============================================================

class ContactPerson(Base):
    """A contact person associated with several departments."""

    __tablename__ = "contact_person"

    id = Column(Integer, primary_key=True)

    name = Column(String(150), nullable=False)

    email = Column(String(255), nullable=False, unique=True)

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    departments = relationship(
        "DepartmentContact",
        back_populates="contact_person",
        cascade="all, delete-orphan",
    )


# ============================================================
# 4. DEPARTMENT CONTACT
# ============================================================

class DepartmentContact(Base):
    """Many-to-many association between departments and contacts."""

    __tablename__ = "department_contact"

    id = Column(Integer, primary_key=True)

    department_id = Column(
        Integer,
        ForeignKey("department.id", ondelete="CASCADE"),
        nullable=False,
    )

    contact_person_id = Column(
        Integer,
        ForeignKey("contact_person.id", ondelete="CASCADE"),
        nullable=False,
    )

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    department = relationship(
        "Department",
        back_populates="contacts",
    )

    contact_person = relationship(
        "ContactPerson",
        back_populates="departments",
    )

    __table_args__ = (
        UniqueConstraint(
            "department_id",
            "contact_person_id",
            name="uq_department_contact",
        ),
    )


# ============================================================
# 5. ANNUAL ROUND
# ============================================================

class AnnualRound(Base):
    """An annual asset maintenance round."""

    __tablename__ = "annual_round"

    id = Column(Integer, primary_key=True)

    fiscal_year = Column(
        Integer,
        nullable=False,
        unique=True,
    )

    name = Column(String(150))

    start_date = Column(Date)

    deadline = Column(Date)

    status = Column(
        RoundStatusType,
        nullable=False,
        default=RoundStatus.DRAFT,
    )

    active_import_id = Column(
        Integer,
        ForeignKey("asset_import.id", use_alter=True),
        nullable=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    round_departments = relationship(
        "RoundDepartment",
        back_populates="annual_round",
        cascade="all, delete-orphan",
    )

    asset_imports = relationship(
        "AssetImport",
        back_populates="annual_round",
        foreign_keys="AssetImport.annual_round_id",
        cascade="all, delete-orphan",
        order_by="AssetImport.imported_at",
    )

    active_import = relationship(
        "AssetImport",
        foreign_keys=[active_import_id],
        post_update=True,
    )


# ============================================================
# 6. ROUND DEPARTMENT
# ============================================================


class RoundDepartment(Base):
    """A department's participation in an annual round."""

    __tablename__ = "round_department"

    id = Column(Integer, primary_key=True)

    annual_round_id = Column(
        Integer,
        ForeignKey("annual_round.id", ondelete="CASCADE"),
        nullable=False,
    )

    department_id = Column(
        Integer,
        ForeignKey("department.id"),
        nullable=False,
    )

    handling_method = Column(
        HandlingMethodType,
        nullable=False,
        default=HandlingMethod.MANUAL,
    )

    status = Column(
        DepartmentStatusType,
        nullable=False,
        default=DepartmentStatus.PENDING,
    )

    deadline = Column(Date)

    sent_at = Column(DateTime(timezone=True))

    answered_at = Column(DateTime(timezone=True))

    annual_round = relationship(
        "AnnualRound",
        back_populates="round_departments",
    )

    department = relationship(
        "Department",
        back_populates="round_departments",
    )

    submissions = relationship(
        "Submission",
        back_populates="round_department",
        cascade="all, delete-orphan",
    )

    email_logs = relationship(
        "EmailLog",
        back_populates="round_department",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint(
            "annual_round_id",
            "department_id",
            name="uq_round_department",
        ),
    )


# ============================================================
# 7. ASSET IMPORT
# ============================================================

class AssetImport(Base):
    """An individual Excel import for an annual round."""

    __tablename__ = "asset_import"

    id = Column(Integer, primary_key=True)

    annual_round_id = Column(
        Integer,
        ForeignKey("annual_round.id", ondelete="CASCADE"),
        nullable=False,
    )

    filename = Column(String(255), nullable=False)

    status = Column(
        ImportStatusType,
        nullable=False,
        default=ImportStatus.PENDING,
    )

    total_rows = Column(Integer, nullable=False, default=0)

    imported_rows = Column(Integer, nullable=False, default=0)

    unmatched_rows = Column(Integer, nullable=False, default=0)

    error_count = Column(Integer, nullable=False, default=0)

    error_description = Column(Text)

    imported_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    annual_round = relationship(
        "AnnualRound",
        back_populates="asset_imports",
        foreign_keys=[annual_round_id],
    )

    assets = relationship(
        "ImportedAsset",
        back_populates="asset_import",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index(
            "ix_asset_import_round",
            "annual_round_id",
        ),
    )

# ============================================================
# 8. IMPORTED ASSET
# ============================================================


class ImportedAsset(Base):
    """An asset imported from KMD Opus."""

    __tablename__ = "imported_asset"

    id = Column(Integer, primary_key=True)

    asset_import_id = Column(
        Integer,
        ForeignKey("asset_import.id", ondelete="CASCADE"),
        nullable=False,
    )

    department_id = Column(
        Integer,
        ForeignKey("department.id"),
        nullable=True,
    )

    asset_number = Column(String(50), nullable=False)

    institution_type = Column(String(100))

    category = Column(String(150))

    profit_center = Column(String(200))

    description = Column(String(255))

    supplementary_information = Column(Text)

    book_value = Column(Numeric(14, 2))

    acquisition_date = Column(Date)

    source_row = Column(Integer)

    asset_import = relationship(
        "AssetImport",
        back_populates="assets",
    )

    department = relationship(
        "Department",
        back_populates="imported_assets",
    )

    __table_args__ = (
        UniqueConstraint(
            "asset_import_id",
            "asset_number",
            name="uq_import_asset_number",
        ),
        Index(
            "ix_imported_asset_department",
            "department_id",
        ),
    )


# ============================================================
# 9. SUBMISSION
# ============================================================

class Submission(Base):
    """A received XFlow or manually registered submission."""

    __tablename__ = "submission"

    id = Column(Integer, primary_key=True)

    submission_uuid = Column(
        String(36),
        nullable=False,
        unique=True,
        default=_new_uuid,
    )

    round_department_id = Column(
        Integer,
        ForeignKey("round_department.id", ondelete="CASCADE"),
        nullable=False,
    )

    source = Column(
        SubmissionSourceType,
        nullable=False,
    )

    status = Column(
        SubmissionStatusType,
        nullable=False,
        default=SubmissionStatus.RECEIVED,
    )

    xflow_reference = Column(
        String(255),
        unique=True,
        nullable=True,
    )

    received_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    notes = Column(Text)

    round_department = relationship(
        "RoundDepartment",
        back_populates="submissions",
    )

    reported_changes = relationship(
        "ReportedChange",
        back_populates="submission",
        cascade="all, delete-orphan",
    )


# ============================================================
# 10. REPORTED CHANGE
# ============================================================


class ReportedChange(Base):
    """A reported acquisition, disposal, improvement or lease change."""

    __tablename__ = "reported_change"

    id = Column(Integer, primary_key=True)

    change_uuid = Column(
        String(36),
        nullable=False,
        unique=True,
        default=_new_uuid,
    )

    submission_id = Column(
        Integer,
        ForeignKey("submission.id", ondelete="CASCADE"),
        nullable=False,
    )

    change_type = Column(
        ChangeTypeType,
        nullable=False,
    )

    existing_asset_id = Column(
        Integer,
        ForeignKey("imported_asset.id"),
        nullable=True,
    )

    asset_number = Column(String(50))

    description = Column(Text)

    voucher_number = Column(String(100))

    change_date = Column(Date)

    amount = Column(Numeric(14, 2))

    acquisition_date = Column(Date)

    notes = Column(Text)

    approval_status = Column(
        ApprovalStatusType,
        nullable=False,
        default=ApprovalStatus.PENDING,
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    submission = relationship(
        "Submission",
        back_populates="reported_changes",
    )

    existing_asset = relationship(
        "ImportedAsset",
    )

    reviews = relationship(
        "ChangeReview",
        back_populates="reported_change",
        cascade="all, delete-orphan",
        order_by="ChangeReview.created_at",
    )

    __table_args__ = (
        CheckConstraint(
            "amount IS NULL OR amount >= 0",
            name="ck_reported_change_amount_nonnegative",
        ),
        Index(
            "ix_reported_change_approval_status",
            "approval_status",
        ),
        Index(
            "ix_reported_change_existing_asset",
            "existing_asset_id",
        ),
    )


# ============================================================
# 11. CHANGE REVIEW
# ============================================================

class ChangeReview(Base):
    """Audit history of individual change reviews."""

    __tablename__ = "change_review"

    id = Column(Integer, primary_key=True)

    reported_change_id = Column(
        Integer,
        ForeignKey("reported_change.id", ondelete="CASCADE"),
        nullable=False,
    )

    previous_status = Column(
        ApprovalStatusType,
        nullable=False,
    )

    new_status = Column(
        ApprovalStatusType,
        nullable=False,
    )

    user_id = Column(
        Integer,
        ForeignKey("user.id"),
        nullable=True,
    )

    reviewed_by = Column(
        String(200),
        nullable=False,
    )

    comment = Column(Text)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    reported_change = relationship(
        "ReportedChange",
        back_populates="reviews",
    )

    user = relationship(
        "User",
        back_populates="reviews",
    )

    __table_args__ = (
        Index(
            "ix_change_review_reported_change",
            "reported_change_id",
        ),
        CheckConstraint(
            "previous_status IN ('pending', 'approved', 'rejected', 'needs_clarification')",
            name="ck_change_review_previous_status",
        ),
        CheckConstraint(
            "new_status IN ('pending', 'approved', 'rejected', 'needs_clarification')",
            name="ck_change_review_new_status",
        ),
    )


# ============================================================
# 12. EMAIL LOG
# ============================================================

class EmailLog(Base):
    """Tracks outgoing invitations and reminders per department."""

    __tablename__ = "email_log"

    id = Column(Integer, primary_key=True)

    round_department_id = Column(
        Integer,
        ForeignKey("round_department.id"),
        nullable=True,
    )

    recipient = Column(String(255), nullable=False)

    subject = Column(String(255))

    email_type = Column(
        EmailTypeType,
        nullable=False,
    )

    status = Column(
        EmailStatusType,
        nullable=False,
        default=EmailStatus.CREATED,
    )

    sent_at = Column(DateTime(timezone=True))

    error_description = Column(Text)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    round_department = relationship(
        "RoundDepartment",
        back_populates="email_logs",
    )

    __table_args__ = (
        Index(
            "ix_email_log_round_department",
            "round_department_id",
        ),
    )


# ============================================================
# 13. XFLOW REPORT
# ============================================================
class IncomingXflowReport(Base):
    """XFlow report awaiting department matching and review."""
    __tablename__ = "incoming_xflow_report"

    id = Column(Integer, primary_key=True)

    annual_round_id = Column(
        Integer,
        ForeignKey("annual_round.id"),
        nullable=False,
    )

    institution_name = Column(String(200), nullable=False)
    contact_name = Column(String(150), nullable=False)
    contact_phone = Column(String(50), nullable=False)

    # Only the report's assets and leasing information, no contracts
    report_data = Column(JSON, nullable=False)

    round_department_id = Column(
        Integer,
        ForeignKey("round_department.id"),
        nullable=True,
    )

    received_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    submission_id = Column(
        Integer,
        ForeignKey("submission.id"),
        unique=True,
        nullable=True,
    )

    __table_args__ = (
        Index("ix_incoming_xflow_report_round", "annual_round_id"),
    )
 