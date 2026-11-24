
"""SQLAlchemy models for annual asset register maintenance."""

import enum
import uuid

from sqlalchemy import (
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
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()


def _new_uuid() -> str:
    """Generate a new UUID."""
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


class RoundCostCenterStatus(str, enum.Enum):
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
    """Create a portable SQLAlchemy enum type."""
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
HandlingMethodType = _enum_type(
    HandlingMethod, "handling_method"
)
RoundCostCenterStatusType = _enum_type(
    RoundCostCenterStatus, "round_cost_center_status"
)
ImportStatusType = _enum_type(
    ImportStatus, "import_status"
)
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
# 1. COST CENTER <-> EMAIL
# ============================================================

class CostCenter(Base):
    """Cost centers identified by a unique cost center number."""

    __tablename__ = "cost_center"

    id = Column(Integer, primary_key=True)

    cost_center_number = Column(
        String(50),
        nullable=False,
        unique=True,
    )

    profit_center_text = Column(
        String(200),
        nullable=False,
    )

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    emails = relationship(
        "CostCenterEmail",
        back_populates="cost_center",
        cascade="all, delete-orphan",
    )

    round_cost_centers = relationship(
        "RoundCostCenter",
        back_populates="cost_center",
    )

    imported_assets = relationship(
        "ImportedAsset",
        back_populates="cost_center",
    )


class CostCenterEmail(Base):
    """Email addresses associated with a cost center."""

    __tablename__ = "cost_center_email"

    id = Column(Integer, primary_key=True)

    cost_center_id = Column(
        Integer,
        ForeignKey("cost_center.id", ondelete="CASCADE"),
        nullable=False,
    )

    name = Column(
        String(150),
        nullable=False,
    )

    email = Column(
        String(255),
        nullable=False,
    )

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    cost_center = relationship(
        "CostCenter",
        back_populates="emails",
    )

    __table_args__ = (
        UniqueConstraint(
            "cost_center_id",
            "email",
            name="uq_cost_center_email",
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

    round_cost_centers = relationship(
        "RoundCostCenter",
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
# 3. ROUND COST CENTER
# ============================================================

class RoundCostCenter(Base):
    """A cost center's participation in an annual round."""

    __tablename__ = "round_cost_center"

    __table_args__ = (
        UniqueConstraint(
            "annual_round_id",
            "cost_center_id",
            name="uq_round_cost_center",
        ),
    )

    id = Column(Integer, primary_key=True)

    annual_round_id = Column(
        Integer,
        ForeignKey("annual_round.id", ondelete="CASCADE"),
        nullable=False,
    )

    cost_center_id = Column(
        Integer,
        ForeignKey("cost_center.id"),
        nullable=False,
    )

    handling_method = Column(
        HandlingMethodType,
        nullable=False,
        default=HandlingMethod.XFLOW,
    )

    status = Column(
        RoundCostCenterStatusType,
        nullable=False,
        default=RoundCostCenterStatus.PENDING,
    )

    deadline = Column(Date)

    sent_at = Column(DateTime(timezone=True))

    answered_at = Column(DateTime(timezone=True))

    annual_round = relationship(
        "AnnualRound",
        back_populates="round_cost_centers",
    )

    cost_center = relationship(
        "CostCenter",
        back_populates="round_cost_centers",
    )

    submissions = relationship(
        "Submission",
        back_populates="round_cost_center",
        cascade="all, delete-orphan",
    )

    email_logs = relationship(
        "EmailLog",
        back_populates="round_cost_center",
    )


# ============================================================
# 4. ASSET IMPORT
# ============================================================

class AssetImport(Base):
    """Tracks the single Excel import from KMD Opus per round."""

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
    """Immutable source data imported from KMD Opus."""

    __tablename__ = "imported_asset"

    __table_args__ = (
        UniqueConstraint(
            "asset_import_id",
            "asset_number",
            name="uq_import_asset_number",
        ),
        Index(
            "ix_imported_asset_cost_center",
            "cost_center_id",
        ),
    )

    id = Column(Integer, primary_key=True)

    asset_import_id = Column(
        Integer,
        ForeignKey("asset_import.id", ondelete="CASCADE"),
        nullable=False,
    )

    cost_center_id = Column(
        Integer,
        ForeignKey("cost_center.id"),
        nullable=True,
    )

    asset_number = Column(String(50), nullable=False)

    institution_type = Column(String(100))

    category = Column(String(150))

    description = Column(String(255))

    supplementary_information = Column(Text)

    book_value = Column(Numeric(14, 2))

    source_email = Column(String(255))

    source_contact_name = Column(String(200))

    acquisition_date = Column(Date)

    source_row = Column(Integer)

    asset_import = relationship(
        "AssetImport",
        back_populates="assets",
    )

    cost_center = relationship(
        "CostCenter",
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

    round_cost_center_id = Column(
        Integer,
        ForeignKey("round_cost_center.id", ondelete="CASCADE"),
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

    round_cost_center = relationship(
        "RoundCostCenter",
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


# ============================================================
# 9. EMAIL LOG
# ============================================================

class EmailLog(Base):
    """Tracks outgoing invitations and reminders."""

    __tablename__ = "email_log"

    id = Column(Integer, primary_key=True)

    round_cost_center_id = Column(
        Integer,
        ForeignKey("round_cost_center.id"),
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

    round_cost_center = relationship(
        "RoundCostCenter",
        back_populates="email_logs",
    )
