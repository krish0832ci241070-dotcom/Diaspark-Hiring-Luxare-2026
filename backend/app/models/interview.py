from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.database.session import Base, TimestampMixin, utc_now


class InterviewRound(Base, TimestampMixin):
    __tablename__ = "interview_rounds"
    __table_args__ = (UniqueConstraint("drive_id", "round_order", name="UQ_ir_drive_order"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drive_id: Mapped[int] = mapped_column(Integer, ForeignKey("campus_drives.id"), nullable=False)
    round_name: Mapped[str] = mapped_column(String(150), nullable=False)
    round_order: Mapped[int] = mapped_column(Integer, nullable=False)
    interview_type: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class InterviewSchedule(Base, TimestampMixin):
    __tablename__ = "interview_schedules"
    __table_args__ = (UniqueConstraint("round_id", "student_id", name="UQ_is_round_student"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    round_id: Mapped[int] = mapped_column(Integer, ForeignKey("interview_rounds.id"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id"), nullable=False)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    mode: Mapped[str] = mapped_column(String(30), default="IN_PERSON", nullable=False)
    meeting_link_or_room: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    student_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_published_to_student: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="SCHEDULED", nullable=False)
    created_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)


class Interviewer(Base, TimestampMixin):
    __tablename__ = "interviewers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    designation: Mapped[str] = mapped_column(String(120), nullable=False)
    expertise_areas: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class InterviewEvaluation(Base, TimestampMixin):
    __tablename__ = "interview_evaluations"
    __table_args__ = (UniqueConstraint("schedule_id", "interviewer_id", name="UQ_ie_schedule_interviewer"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schedule_id: Mapped[int] = mapped_column(Integer, ForeignKey("interview_schedules.id"), nullable=False)
    interviewer_id: Mapped[int] = mapped_column(Integer, ForeignKey("interviewers.id"), nullable=False)
    technical_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    communication_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    problem_solving_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    overall_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    decision: Mapped[str] = mapped_column(String(30), nullable=False)
    internal_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class InterviewFeedback(Base, TimestampMixin):
    __tablename__ = "interview_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    evaluation_id: Mapped[int] = mapped_column(Integer, ForeignKey("interview_evaluations.id", ondelete="CASCADE"), nullable=False)
    topic_or_question: Mapped[str] = mapped_column(String(500), nullable=False)
    score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
