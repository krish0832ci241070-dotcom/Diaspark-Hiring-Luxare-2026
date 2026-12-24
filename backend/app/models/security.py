import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid
from app.database.session import Base, TimestampMixin, utc_now


class ExaminationSecuritySettings(Base, TimestampMixin):
    __tablename__ = "examination_security_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(Integer, ForeignKey("examinations.id", ondelete="CASCADE"), unique=True, nullable=False)
    require_fullscreen: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_tab_switch_violations: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    enable_tab_switch_warning: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_submit_on_violation: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    restrict_copy_paste: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    restrict_right_click: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_webcam_monitoring: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enable_screen_monitoring: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_mobile_exam: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    require_secure_browser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    single_session_only: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    warning_threshold: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    enable_proctoring: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    violation_action: Mapped[str] = mapped_column(String(20), default="UNDER_REVIEW", nullable=False)
    require_microphone: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enable_multiple_face_detection: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    session_idle_timeout_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)


class ExaminationActivityLog(Base, TimestampMixin):
    __tablename__ = "examination_activity_logs"
    __table_args__ = (
        Index(
            "UX_exam_activity_logs_client_event",
            "attempt_id",
            "client_event_id",
            unique=True,
            mssql_where=text("client_event_id IS NOT NULL"),
            sqlite_where=text("client_event_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(Integer, ForeignKey("student_examination_attempts.id", ondelete="CASCADE"), nullable=False)
    client_event_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="WARNING", nullable=False)
    details_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    admin_review_status: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ProctoringSession(Base, TimestampMixin):
    __tablename__ = "proctoring_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(Integer, ForeignKey("student_examination_attempts.id", ondelete="CASCADE"), unique=True, nullable=False)
    consent_given: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    webcam_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    baseline_photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    risk_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class ProctoringEvent(Base, TimestampMixin):
    __tablename__ = "proctoring_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    proctoring_session_id: Mapped[int] = mapped_column(Integer, ForeignKey("proctoring_sessions.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    face_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    confidence_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    snapshot_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ExamAttemptSession(Base, TimestampMixin):
    __tablename__ = "exam_attempt_sessions"
    __table_args__ = (
        Index(
            "UX_exam_attempt_sessions_active_student",
            "student_id",
            unique=True,
            mssql_where=text("is_active = 1"),
            sqlite_where=text("is_active = 1"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("student_examination_attempts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    last_heartbeat_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class CandidateExamRestriction(Base, TimestampMixin):
    __tablename__ = "candidate_exam_restrictions"
    __table_args__ = (
        CheckConstraint(
            "restriction_status IN ('PENDING_REVIEW', 'DISQUALIFIED', 'RELEASED')",
            name="CK_candidate_exam_restrictions_status",
        ),
        Index(
            "UX_candidate_exam_restrictions_active",
            "student_id",
            "exam_id",
            unique=True,
            mssql_where=text("is_active = 1"),
            sqlite_where=text("is_active = 1"),
        ),
        Index(
            "IX_candidate_exam_restrictions_status",
            "is_active",
            "restriction_status",
            "restricted_at",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    exam_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False
    )
    attempt_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("student_examination_attempts.id", ondelete="CASCADE"),
        nullable=False,
    )
    restriction_reason: Mapped[str] = mapped_column(String(500), nullable=False)
    restriction_status: Mapped[str] = mapped_column(String(30), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    restricted_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    reviewed_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    review_note: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
