from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
import uuid
from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator


# --- Auth ---
class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    portal: Optional[Literal["ADMIN", "STUDENT"]] = None


class FirebaseLoginRequest(BaseModel):
    id_token: str = Field(min_length=1)
    google_access_token: Optional[SecretStr] = None
    portal: Optional[Literal["ADMIN", "STUDENT"]] = None


class RefreshRequest(BaseModel):
    refresh_token: str


class UserSummary(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str
    account_status: str = "ACTIVE"
    permissions: List[str] = []
    employee_code: Optional[str] = None
    department: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserSummary


# --- Colleges ---
class CollegeCreate(BaseModel):
    name: str
    code: str
    city: str
    state: str
    address: Optional[str] = None
    tpo_name: Optional[str] = None
    tpo_email: Optional[str] = None
    tpo_phone: Optional[str] = None


class CollegeUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    address: Optional[str] = None
    tpo_name: Optional[str] = None
    tpo_email: Optional[str] = None
    tpo_phone: Optional[str] = None
    is_active: Optional[bool] = None


# --- Students ---
class StudentCreate(BaseModel):
    full_name: str
    email: EmailStr
    mobile_number: str
    student_code: Optional[str] = None
    college_id: Optional[int] = None
    college_name: Optional[str] = None
    branch: str
    academic_year: str = "Final Year"
    graduation_year: int
    registration_number: Optional[str] = None
    cgpa: Optional[Decimal] = None
    semester: Optional[str] = None
    marks_10th: Optional[Decimal] = None
    marks_12th: Optional[Decimal] = None
    resume_url: Optional[str] = None
    account_status: Literal["ACTIVE", "INACTIVE"] = "ACTIVE"
    assigned_exam_id: Optional[int] = None
    password: str = Field(min_length=6)


class StudentSelfRegister(BaseModel):
    """Public self-registration payload — no admin token required."""
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    mobile_number: str = Field(min_length=10, max_length=15)
    password: str = Field(min_length=8)
    college_id: int
    branch: str = Field(min_length=2, max_length=100)
    academic_year: str = Field(min_length=2, max_length=30)
    graduation_year: int = Field(ge=2020, le=2035)
    registration_number: str = Field(min_length=2, max_length=100)
    cgpa: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("10"))
    semester: Optional[str] = Field(default=None, max_length=20)
    marks_10th: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("100"))
    marks_12th: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("100"))


class GoogleStudentRegistrationRequest(BaseModel):
    id_token: str = Field(min_length=1)
    google_access_token: Optional[SecretStr] = None
    full_name: str = Field(min_length=2, max_length=150)
    mobile_number: str = Field(min_length=10, max_length=15)
    college_id: int
    branch: str = Field(min_length=2, max_length=100)
    academic_year: str = Field(min_length=2, max_length=30)
    graduation_year: int = Field(ge=2020, le=2035)
    registration_number: str = Field(min_length=2, max_length=100)
    cgpa: Decimal = Field(ge=Decimal("0"), le=Decimal("10"))
    semester: str = Field(min_length=1, max_length=20)
    marks_10th: Decimal = Field(ge=Decimal("0"), le=Decimal("100"))
    marks_12th: Decimal = Field(ge=Decimal("0"), le=Decimal("100"))

    @field_validator(
        "full_name",
        "mobile_number",
        "branch",
        "academic_year",
        "registration_number",
        "semester",
    )
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("This field cannot be blank")
        return normalized


class StudentUpdate(BaseModel):
    full_name: Optional[str] = None
    mobile_number: Optional[str] = None
    branch: Optional[str] = None
    academic_year: Optional[str] = None
    graduation_year: Optional[int] = None
    cgpa: Optional[Decimal] = None
    semester: Optional[str] = None
    marks_10th: Optional[Decimal] = None
    marks_12th: Optional[Decimal] = None
    resume_url: Optional[str] = None
    is_active: Optional[bool] = None
    account_status: Optional[Literal["ACTIVE", "INACTIVE"]] = None


class StudentProfileChangeRequestCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    mobile_number: str = Field(min_length=10, max_length=15)
    college_id: int
    registration_number: str = Field(min_length=2, max_length=100)
    branch: str = Field(min_length=2, max_length=100)
    academic_year: str = Field(min_length=2, max_length=30)
    graduation_year: int = Field(ge=2020, le=2035)
    cgpa: Decimal = Field(ge=Decimal("0"), le=Decimal("10"))


class StudentPreExamConfirmRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    mobile_number: str = Field(min_length=10, max_length=15)
    registration_number: str = Field(min_length=2, max_length=100)
    branch: str = Field(min_length=2, max_length=100)
    academic_year: str = Field(min_length=2, max_length=30)
    graduation_year: int = Field(ge=2020, le=2035)
    cgpa: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("10"))
    semester: Optional[str] = Field(default=None, max_length=20)
    marks_10th: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("100"))
    marks_12th: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("100"))


class StudentProfileChangeReviewRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    review_note: Optional[str] = Field(default=None, max_length=500)


# --- Campus Drives ---
class DriveCreate(BaseModel):
    title: str
    drive_code: str
    description: Optional[str] = None
    drive_date: date
    location: str
    eligible_branches: List[str] = []
    eligible_years: List[str] = []
    registration_limit: Optional[int] = None
    rounds_config: List[str] = []
    college_ids: List[int] = []


class DriveUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    drive_date: Optional[date] = None
    location: Optional[str] = None
    eligible_branches: Optional[List[str]] = None
    eligible_years: Optional[List[str]] = None
    registration_limit: Optional[int] = None
    rounds_config: Optional[List[str]] = None
    is_active: Optional[bool] = None


class AssignStudentsRequest(BaseModel):
    student_ids: List[int]


# --- Questions ---
class QuestionOptionIn(BaseModel):
    option_label: str = Field(pattern="^[ABCD]$")
    option_text: str
    is_correct: bool = False


class QuestionCreate(BaseModel):
    category_id: int
    question_text: str
    difficulty: str = Field(default="MEDIUM", pattern="^(EASY|MEDIUM|HARD)$")
    marks: Decimal = Decimal("1.00")
    negative_marks: Decimal = Decimal("0.00")
    explanation: Optional[str] = None
    options: List[QuestionOptionIn] = Field(min_length=4, max_length=4)


class QuestionUpdate(BaseModel):
    category_id: Optional[int] = None
    question_text: Optional[str] = None
    difficulty: Optional[str] = None
    marks: Optional[Decimal] = None
    negative_marks: Optional[Decimal] = None
    explanation: Optional[str] = None
    is_active: Optional[bool] = None
    options: Optional[List[QuestionOptionIn]] = None


# --- Examinations ---
class QuestionRuleIn(BaseModel):
    category_id: int
    difficulty: Optional[str] = None
    question_count: int = Field(gt=0)


class ExamCreate(BaseModel):
    drive_id: int
    title: str
    exam_code: str
    description: Optional[str] = None
    instructions: Optional[str] = None
    duration_minutes: int = Field(gt=0)
    total_questions: int = Field(gt=0)
    total_marks: Decimal
    passing_marks: Decimal
    start_window: datetime
    end_window: datetime
    question_rules: List[QuestionRuleIn] = []


class ExamUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    instructions: Optional[str] = None
    duration_minutes: Optional[int] = Field(default=None, gt=0)
    total_questions: Optional[int] = Field(default=None, gt=0)
    total_marks: Optional[Decimal] = Field(default=None, gt=0)
    passing_marks: Optional[Decimal] = Field(default=None, ge=0)
    start_window: Optional[datetime] = None
    end_window: Optional[datetime] = None
    status: Optional[str] = None
    question_rules: Optional[List[QuestionRuleIn]] = None


# --- Student Examination (STRICT: NEVER EXPOSE is_correct OR MARKS) ---
class StudentOptionOut(BaseModel):
    option_id: int
    option_label: str
    option_text: str


class StudentQuestionOut(BaseModel):
    attempt_question_id: int
    question_order: int
    category_name: str
    question_text: str
    marks: float
    negative_marks: float
    options: List[StudentOptionOut]
    selected_option_id: Optional[int] = None
    is_marked_for_review: bool = False


class StartExamRequest(BaseModel):
    consent_given: bool = False
    is_mobile: bool = False
    camera_permission_granted: bool = False
    microphone_permission_granted: bool = False


class SaveAnswerRequest(BaseModel):
    attempt_question_id: int
    selected_option_id: Optional[int] = None
    is_marked_for_review: bool = False


class SavePaperAnswerRequest(BaseModel):
    question_number: int = Field(gt=0)
    selected_option: Optional[str] = Field(default=None, pattern="^[ABCD]$")
    is_marked_for_review: bool = False


class SubmitExamRequest(BaseModel):
    submission_type: str = "MANUAL"


class ActivityLogRequest(BaseModel):
    event_id: Optional[uuid.UUID] = None
    event_type: Literal[
        "TAB_SWITCH",
        "WINDOW_BLUR",
        "FULLSCREEN_EXIT",
        "SCREEN_CAPTURE_ATTEMPT",
        "PRINT_ATTEMPT",
        "COPY_PASTE_ATTEMPT",
        "RIGHT_CLICK_BLOCKED",
        "RESTRICTED_SHORTCUT_ATTEMPT",
        "CAMERA_DISCONNECTED",
        "FACE_NOT_DETECTED",
        "MULTIPLE_FACES",
    ]
    severity: str = "WARNING"
    details: Optional[dict] = None


class ProctoringCheckRequest(BaseModel):
    event_type: Literal["PERIODIC_CHECK"] = "PERIODIC_CHECK"
    metadata: Optional[dict] = None


class FaceFrameRequest(BaseModel):
    image_data: str = Field(min_length=100, max_length=350_000)


# --- HR Review & Security ---
class ManualReviewRequest(BaseModel):
    obtained_marks: Decimal
    hr_remarks: Optional[str] = None
    override_reason: str = Field(min_length=3)
    proctoring_review_status: str = "CLEAR"


class SecuritySettingsUpdate(BaseModel):
    enable_proctoring: bool = True
    require_fullscreen: bool = True
    max_tab_switch_violations: int = Field(default=3, ge=1, le=50)
    warning_threshold: int = Field(default=2, ge=0, le=49)
    violation_action: Literal["UNDER_REVIEW", "DISQUALIFY"] = "UNDER_REVIEW"
    session_idle_timeout_seconds: int = Field(default=300, ge=60, le=1800)
    enable_tab_switch_warning: bool = True
    auto_submit_on_violation: bool = True
    restrict_copy_paste: bool = True
    restrict_right_click: bool = True
    enable_webcam_monitoring: bool = False
    require_microphone: bool = False
    enable_multiple_face_detection: bool = True
    enable_screen_monitoring: bool = False
    allow_mobile_exam: bool = False
    require_secure_browser: bool = False
    single_session_only: bool = True


class RestrictionReviewRequest(BaseModel):
    decision: Literal["RESTORE", "DISQUALIFY"]
    review_note: Optional[str] = Field(default=None, max_length=500)


# --- Interviews ---
class InterviewRoundCreate(BaseModel):
    drive_id: int
    round_name: str
    round_order: int = 1
    interview_type: str
    description: Optional[str] = None


class InterviewAssignStudentsRequest(BaseModel):
    student_ids: List[int]
    scheduled_start: datetime
    scheduled_end: datetime
    mode: str = "IN_PERSON"
    meeting_link_or_room: Optional[str] = None
    student_instructions: Optional[str] = None
    is_published_to_student: bool = True


class AssignInterviewerRequest(BaseModel):
    interviewer_id: int


class FeedbackItemIn(BaseModel):
    topic_or_question: str
    score: Optional[Decimal] = None
    remarks: Optional[str] = None


class EvaluationCreate(BaseModel):
    technical_score: Decimal
    communication_score: Decimal
    problem_solving_score: Decimal
    overall_score: Decimal
    decision: str
    internal_remarks: Optional[str] = None
    feedback_items: List[FeedbackItemIn] = []


# --- Employees / Admins ---
class EmployeeCreate(BaseModel):
    full_name: str
    email: EmailStr
    mobile: Optional[str] = None
    employee_code: Optional[str] = None
    department: Optional[str] = None
    role: str
    designation: Optional[str] = "Technical Panelist"
    expertise_areas: Optional[str] = None
    account_status: Literal["ACTIVE", "INACTIVE"] = "ACTIVE"
    assigned_exam_ids: List[int] = []
    password: str = Field(min_length=6)


class EmployeeToggle(BaseModel):
    is_active: bool


class AssignExaminersRequest(BaseModel):
    examiner_ids: List[int]
