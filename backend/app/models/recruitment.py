from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.session import Base, TimestampMixin, utc_now


class College(Base, TimestampMixin):
    __tablename__ = "colleges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    tpo_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    tpo_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tpo_phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    students: Mapped[list["Student"]] = relationship(back_populates="college")


class Student(Base, TimestampMixin):
    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("college_id", "registration_number", name="UQ_students_college_reg"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    college_id: Mapped[int] = mapped_column(Integer, ForeignKey("colleges.id"), nullable=False)
    student_code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    registration_number: Mapped[str] = mapped_column(String(100), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(20), nullable=False)
    branch: Mapped[str] = mapped_column(String(100), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(30), nullable=False)
    graduation_year: Mapped[int] = mapped_column(Integer, nullable=False)
    cgpa: Mapped[Optional[Decimal]] = mapped_column(Numeric(4, 2), nullable=True)
    semester: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    marks_10th: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    marks_12th: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    resume_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    college: Mapped["College"] = relationship(back_populates="students")


class StudentProfileChangeRequest(Base, TimestampMixin):
    __tablename__ = "student_profile_change_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="CK_student_profile_change_requests_status",
        ),
        Index(
            "UX_student_profile_change_requests_pending",
            "student_id",
            unique=True,
            mssql_where=text("status = 'PENDING'"),
            sqlite_where=text("status = 'PENDING'"),
        ),
        Index(
            "IX_student_profile_change_requests_status",
            "status",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
    )
    proposed_values_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False)
    reviewed_by: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        nullable=True,
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    review_note: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)


class CampusDrive(Base, TimestampMixin):
    __tablename__ = "campus_drives"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drive_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    drive_date: Mapped[date] = mapped_column(Date, nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    eligible_branches_json: Mapped[str] = mapped_column(Text, nullable=False)
    eligible_years_json: Mapped[str] = mapped_column(Text, nullable=False)
    registration_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rounds_config_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)


class DriveCollege(Base, TimestampMixin):
    __tablename__ = "drive_colleges"
    __table_args__ = (UniqueConstraint("drive_id", "college_id", name="UQ_drive_colleges_pair"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drive_id: Mapped[int] = mapped_column(Integer, ForeignKey("campus_drives.id", ondelete="CASCADE"), nullable=False)
    college_id: Mapped[int] = mapped_column(Integer, ForeignKey("colleges.id"), nullable=False)


class StudentDriveRegistration(Base, TimestampMixin):
    __tablename__ = "student_drive_registrations"
    __table_args__ = (UniqueConstraint("drive_id", "student_id", name="UQ_sdr_drive_student"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drive_id: Mapped[int] = mapped_column(Integer, ForeignKey("campus_drives.id"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id"), nullable=False)
    registration_status: Mapped[str] = mapped_column(String(30), default="REGISTERED", nullable=False)
    registered_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
