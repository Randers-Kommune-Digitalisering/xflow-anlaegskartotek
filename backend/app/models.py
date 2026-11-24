
"""SQLAlchemy models for annual asset register maintenance."""

import enum
import uuid

from sqlalchemy import (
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
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"


class HandlingMethod(str, enum.Enum):
    XFLOW = "xflow"
    MEETING = "meeting"
    MANUAL = "manual"


class DepartmentStatus(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    ANSWERED = "answered"
    UNDER_REVIEW = "under_review"
    COMPLETED = "completed"


class ImportStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


class SubmissionSource(str, enum.Enum):
    XFLOW = "xflow"
    MEETING = "meeting"
    MANUAL = "manual"


class SubmissionStatus(str, enum.Enum):
    RECEIVED = "received"
    UNDER_REVIEW = "under_review"
    PROCESSED = "processed"


class ChangeType(str, enum.Enum):
    ACQUISITION = "acquisition"
    DISPOSAL = "disposal"
    IMPROVEMENT = "improvement"
    LEASE_AGREEMENT = "lease_agreement"
    LEASE_TERMINATION = "lease_termination"


class ApprovalStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class EmailType(str, enum.Enum):
    INVITATION = "invitation"
    REMINDER = "reminder"
    OTHER = "other"


class EmailStatus(str, enum.Enum):
    CREATED = "created"
    SENT = "sent"
    FAILED = "failed"


# ============================================================
# ENUM TYPES
# ============================================================

def _enum_type(enum_class, name: str, length: int = 32):
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=length,
        values_callable=lambda members: [
            member.value for member in members
        ],
    )


RoundStatusType = _enum_type(RoundStatus, "round_status")
HandlingMethodType = _enum_type(HandlingMethod, "handling_method")
DepartmentStatusType = _enum_type(
    DepartmentStatus, "department_status"
)
ImportStatusType = _enum_type(ImportStatus, "import_status")
SubmissionSourceType = _enum_type(
    SubmissionSource, "submission_source"
)
SubmissionStatusType = _enum_type(
    SubmissionStatus, "submission_status"
)
ChangeTypeType = _enum_type(ChangeType, "change_type")
ApprovalStatusType = _enum_type(
    ApprovalStatus, "approval_status"
)
EmailTypeType = _enum_type(EmailType, "email_type")
EmailStatusType = _enum_type(EmailStatus, "email_status")


# ============================================================
# 1. DEPARTMENT
# ============================================================

class Department(Base):
    """An organizational unit identified by its profit center text."""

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


class DepartmentContact(Base):
    """Contacts associated with an organizational unit."""

    __tablename__ = "department_contact"

    id = Column(Integer, primary_key=True)

    department_id = Column(
        Integer,
        ForeignKey("department.id", ondelete="CASCADE"),
        nullable=False,
    )

    name = Column(String(150), nullable=False)

    email = Column(String(255), nullable=False)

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

    __table_args__ = (
        UniqueConstraint(
            "department_id",
            "email",
            name="uq_department_contact_email",
        ),
    )


# ============================================================
# 2. ANNUAL ROUND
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

    asset_import = relationship(
        "AssetImport",
        back_populates="annual_round",
        cascade="all, delete-orphan",
        uselist=False,
    )


# ============================================================
# 3. ROUND DEPARTMENT
# ============================================================

class RoundDepartment(Base):
    """An organizational unit's participation in an annual round."""

    __tablename__ = "round_department"

    __table_args__ = (
        UniqueConstraint(
            "annual_round_id",
            "department_id",
            name="uq_round_department",
        ),
    )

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
        default=HandlingMethod.XFLOW,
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
    )


# ============================================================
# 4. ASSET IMPORT
# ============================================================

class AssetImport(Base):
    """Tracks the Excel import for an annual round."""

    __tablename__ = "asset_import"

    id = Column(Integer, primary_key=True)

    annual_round_id = Column(
        Integer,
        ForeignKey("annual_round.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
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
        back_populates="asset_import",
    )

    assets = relationship(
        "ImportedAsset",
        back_populates="asset_import",
        cascade="all, delete-orphan",
    )


# ============================================================
# 5. IMPORTED ASSET
# ============================================================

class ImportedAsset(Base):
    """Asset data imported from KMD Opus."""

    __tablename__ = "imported_asset"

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


# ============================================================
# 6. SUBMISSION
# ============================================================

class Submission(Base):
    """A received XFlow submission or manually registered meeting."""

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
# 7. REPORTED CHANGE
# ============================================================

class ReportedChange(Base):
    """A reported asset change awaiting individual approval."""

    __tablename__ = "reported_change"

    __table_args__ = (
        CheckConstraint(
            "amount IS NULL OR amount >= 0",
            name="ck_reported_change_amount_nonnegative",
        ),
        Index(
            "ix_reported_change_approval_status",
            "approval_status",
        ),
    )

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

    reviews = relationship(
        "ChangeReview",
        back_populates="reported_change",
        cascade="all, delete-orphan",
        order_by="ChangeReview.created_at",
    )


# ============================================================
# 8. CHANGE REVIEW
# ============================================================

class ChangeReview(Base):
    """Audit history of individual reported change reviews."""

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

    reviewed_by = Column(String(200), nullable=False)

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


# ============================================================
# 9. EMAIL LOG
# ============================================================

class EmailLog(Base):
    """Tracks outgoing invitations and reminders."""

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
