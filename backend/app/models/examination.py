from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.session import Base, TimestampMixin, utc_now


class Examination(Base, TimestampMixin):
    __tablename__ = "examinations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drive_id: Mapped[int] = mapped_column(Integer, ForeignKey("campus_drives.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    exam_code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    total_marks: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    passing_marks: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    start_window: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_window: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    paper_file_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    paper_file_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="DRAFT", nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)


class ExamPaperVersion(Base, TimestampMixin):
    __tablename__ = "examination_paper_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("examinations.id"), nullable=False
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ExaminationCategory(Base, TimestampMixin):
    __tablename__ = "examination_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Question(Base, TimestampMixin):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(Integer, ForeignKey("examination_categories.id"), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), default="MEDIUM", nullable=False)
    marks: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("1.00"), nullable=False)
    negative_marks: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("0.00"), nullable=False)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)

    options: Mapped[list["QuestionOption"]] = relationship(back_populates="question", cascade="all, delete-orphan")


class QuestionOption(Base, TimestampMixin):
    __tablename__ = "question_options"
    __table_args__ = (UniqueConstraint("question_id", "option_label", name="UQ_question_options_label"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    option_label: Mapped[str] = mapped_column(String(1), nullable=False)
    option_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    question: Mapped["Question"] = relationship(back_populates="options")


class ExaminationQuestionRule(Base, TimestampMixin):
    __tablename__ = "examination_question_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(Integer, ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False)
    category_id: Mapped[int] = mapped_column(Integer, ForeignKey("examination_categories.id"), nullable=False)
    difficulty: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    question_count: Mapped[int] = mapped_column(Integer, nullable=False)


class ExamPaperAnswerKey(Base, TimestampMixin):
    __tablename__ = "exam_paper_answer_keys"
    __table_args__ = (
        UniqueConstraint("exam_id", "question_number", name="UQ_exam_paper_answer_key_question"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False
    )
    question_number: Mapped[int] = mapped_column(Integer, nullable=False)
    question_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    option_a: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    option_b: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    option_c: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    option_d: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    correct_option: Mapped[str] = mapped_column(String(1), nullable=False)
    marks: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    negative_marks: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("0.00"), nullable=False)


class StudentPaperAnswer(Base, TimestampMixin):
    __tablename__ = "student_paper_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_number", name="UQ_student_paper_answer_question"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("student_examination_attempts.id", ondelete="CASCADE"), nullable=False
    )
    question_number: Mapped[int] = mapped_column(Integer, nullable=False)
    selected_option: Mapped[Optional[str]] = mapped_column(String(1), nullable=True)
    is_marked_for_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    answered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class StudentExaminationAssignment(Base, TimestampMixin):
    __tablename__ = "student_examination_assignments"
    __table_args__ = (UniqueConstraint("exam_id", "student_id", name="UQ_sea_exam_student"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(Integer, ForeignKey("examinations.id"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id"), nullable=False)
    assigned_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="ASSIGNED", nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class StudentExaminationAttempt(Base, TimestampMixin):
    __tablename__ = "student_examination_attempts"
    __table_args__ = (UniqueConstraint("assignment_id", "attempt_number", name="UQ_attempts_assignment_num"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assignment_id: Mapped[int] = mapped_column(Integer, ForeignKey("student_examination_assignments.id"), nullable=False)
    exam_id: Mapped[int] = mapped_column(Integer, ForeignKey("examinations.id"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id"), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="IN_PROGRESS", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    must_submit_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    submission_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    violation_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    client_ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)


class AttemptQuestion(Base, TimestampMixin):
    __tablename__ = "attempt_questions"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="UQ_attempt_q_unique"),
        UniqueConstraint("attempt_id", "question_order", name="UQ_attempt_q_order"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(Integer, ForeignKey("student_examination_attempts.id", ondelete="CASCADE"), nullable=False)
    question_id: Mapped[int] = mapped_column(Integer, ForeignKey("questions.id"), nullable=False)
    question_order: Mapped[int] = mapped_column(Integer, nullable=False)
    option_order_json: Mapped[str] = mapped_column(String(500), nullable=False)


class StudentAnswer(Base, TimestampMixin):
    __tablename__ = "student_answers"
    __table_args__ = (UniqueConstraint("attempt_id", "attempt_question_id", name="UQ_student_answers_aq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(Integer, ForeignKey("student_examination_attempts.id"), nullable=False)
    attempt_question_id: Mapped[int] = mapped_column(Integer, ForeignKey("attempt_questions.id"), nullable=False)
    selected_option_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("question_options.id"), nullable=True)
    is_marked_for_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    answered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class ExaminationResult(Base, TimestampMixin):
    __tablename__ = "examination_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(Integer, ForeignKey("student_examination_attempts.id"), unique=True, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    attempted_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_answers: Mapped[int] = mapped_column(Integer, nullable=False)
    incorrect_answers: Mapped[int] = mapped_column(Integer, nullable=False)
    unanswered_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    total_marks: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    obtained_marks: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    negative_marks: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    percentage: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    passing_marks: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    pass_fail_status: Mapped[str] = mapped_column(String(20), nullable=False)
    time_taken_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    proctoring_review_status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False)
    hr_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_manually_overridden: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    override_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    overridden_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    overridden_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ExamExaminerAssignment(Base, TimestampMixin):
    __tablename__ = "exam_examiners"
    __table_args__ = (UniqueConstraint("exam_id", "user_id", name="UQ_exam_examiners_pair"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    assigned_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
