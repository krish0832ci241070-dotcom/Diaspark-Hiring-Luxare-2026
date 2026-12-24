from datetime import datetime, timedelta
from decimal import Decimal
import base64
import binascii
import hashlib
import hmac
import json
import secrets
import uuid
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database.session import get_db, utc_now
from app.models.auth import User
from app.models.examination import (
    AttemptQuestion,
    ExamPaperAnswerKey,
    Examination,
    ExaminationCategory,
    ExaminationResult,
    Question,
    QuestionOption,
    StudentAnswer,
    StudentExaminationAssignment,
    StudentExaminationAttempt,
    StudentPaperAnswer,
)
from app.models.interview import InterviewRound, InterviewSchedule
from app.models.recruitment import (
    CampusDrive,
    College,
    Student,
    StudentDriveRegistration,
    StudentProfileChangeRequest,
)
from app.models.security import (
    CandidateExamRestriction,
    ExamAttemptSession,
    ExaminationActivityLog,
    ExaminationSecuritySettings,
    ProctoringEvent,
    ProctoringSession,
)
from app.schemas.common import (
    ActivityLogRequest,
    FaceFrameRequest,
    ProctoringCheckRequest,
    SaveAnswerRequest,
    SavePaperAnswerRequest,
    StartExamRequest,
    StudentPreExamConfirmRequest,
    StudentProfileChangeRequestCreate,
    StudentOptionOut,
    StudentQuestionOut,
    SubmitExamRequest,
)
from app.security.dependencies import require_roles
from app.services.evaluator import evaluate_and_finalize_attempt
from app.services.exam_schedule import exam_schedule_now
from app.services.paper_generator import generate_random_paper_for_attempt
from app.services.audit_service import record_audit_log
from app.services.websocket_manager import ws_manager
from app.services import exam_papers

router = APIRouter(prefix="/api/student", tags=["Student Portal & Examination"])
EXAM_SESSION_HEADER = "x-exam-session-token"
VIOLATION_EVENT_TYPES = {
    "TAB_SWITCH",
    "WINDOW_BLUR",
    "FULLSCREEN_EXIT",
    "SCREEN_CAPTURE_ATTEMPT",
    "PRINT_ATTEMPT",
    "COPY_PASTE_ATTEMPT",
    "RIGHT_CLICK_BLOCKED",
    "RESTRICTED_SHORTCUT_ATTEMPT",
    "CAMERA_DISCONNECTED",
}
IMMEDIATE_LOGOUT_EVENT_TYPES = {
    "TAB_SWITCH",
    "WINDOW_BLUR",
    "FULLSCREEN_EXIT",
    "SCREEN_CAPTURE_ATTEMPT",
}
SUSPICIOUS_EVENT_TYPES = {"FACE_NOT_DETECTED", "MULTIPLE_FACES"}

SUBMISSION_CONFIRMATION = (
    "Your aptitude assessment has been successfully submitted. "
    "Thank you for participating in the Diaspark Hiring recruitment process."
)
def _exam_schedule_now() -> datetime:
    return exam_schedule_now()


def _get_student_for_user(db: Session, user: User) -> Student:
    stu = db.query(Student).filter(Student.user_id == user.id).first()
    if not stu or not stu.is_active:
        raise HTTPException(
            status_code=403,
            detail="Access denied: a registered and approved candidate profile is required",
        )
    return stu


def _student_profile_complete(student: Student) -> bool:
    """Core identity fields must be present. Academic extras (cgpa, marks, semester)
    are informational and should NOT block exam access."""
    return bool(
        student.full_name and student.full_name.strip()
        and student.mobile_number and student.mobile_number.strip()
        and student.college_id
        and student.registration_number and student.registration_number.strip()
        and student.branch and student.branch.strip()
        and student.academic_year and student.academic_year.strip()
        and student.graduation_year
    )


def _session_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _get_owned_attempt(
    db: Session,
    student: Student,
    attempt_id: int,
    request: Request,
) -> tuple[StudentExaminationAttempt, ExamAttemptSession]:
    attempt = (
        db.query(StudentExaminationAttempt)
        .filter(
            StudentExaminationAttempt.id == attempt_id,
            StudentExaminationAttempt.student_id == student.id,
        )
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=404, detail="Access denied: examination attempt not found")

    provided_token = request.headers.get(EXAM_SESSION_HEADER, "")
    exam_session = (
        db.query(ExamAttemptSession)
        .filter(
            ExamAttemptSession.attempt_id == attempt.id,
            ExamAttemptSession.student_id == student.id,
            ExamAttemptSession.is_active == True,
        )
        .first()
    )
    if (
        not provided_token
        or not exam_session
        or not hmac.compare_digest(exam_session.token_hash, _session_token_hash(provided_token))
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: a valid examination session is required",
        )

    if attempt.is_locked or attempt.status != "IN_PROGRESS":
        raise HTTPException(status_code=409, detail=f"Examination attempt is {attempt.status.lower()}")

    now = utc_now()
    settings = (
        db.query(ExaminationSecuritySettings)
        .filter(ExaminationSecuritySettings.exam_id == attempt.exam_id)
        .first()
    )
    idle_timeout = settings.session_idle_timeout_seconds if settings else 300
    if exam_session.last_heartbeat_at + timedelta(seconds=idle_timeout) < now:
        evaluate_and_finalize_attempt(db, attempt, "TIMER_EXPIRED")
        db.commit()
        raise HTTPException(status_code=410, detail="Examination session expired after inactivity")

    if attempt.must_submit_at <= now:
        evaluate_and_finalize_attempt(db, attempt, "TIMER_EXPIRED")
        db.commit()
        raise HTTPException(status_code=410, detail="Examination time has expired")

    return attempt, exam_session


def _active_restriction(
    db: Session,
    student_id: int,
    exam_id: int,
) -> Optional[CandidateExamRestriction]:
    return (
        db.query(CandidateExamRestriction)
        .filter(
            CandidateExamRestriction.student_id == student_id,
            CandidateExamRestriction.exam_id == exam_id,
            CandidateExamRestriction.is_active == True,
        )
        .first()
    )


def _record_violation(
    db: Session,
    student: Student,
    attempt: StudentExaminationAttempt,
    event_type: str,
    details: Optional[dict] = None,
    client_event_id: Optional[uuid.UUID] = None,
) -> dict:
    if client_event_id:
        existing_event = (
            db.query(ExaminationActivityLog)
            .filter(
                ExaminationActivityLog.attempt_id == attempt.id,
                ExaminationActivityLog.client_event_id == client_event_id,
            )
            .first()
        )
        if existing_event:
            settings = (
                db.query(ExaminationSecuritySettings)
                .filter(ExaminationSecuritySettings.exam_id == attempt.exam_id)
                .first()
            )
            return {
                "is_violation": event_type in VIOLATION_EVENT_TYPES,
                "is_suspicious": event_type in SUSPICIOUS_EVENT_TYPES,
                "violation_count": attempt.violation_count,
                "max_violations": settings.max_tab_switch_violations if settings else 3,
                "warning_threshold": settings.warning_threshold if settings else 2,
                "terminated": False,
                "status": attempt.status,
                "message": None,
            }

    settings = (
        db.query(ExaminationSecuritySettings)
        .filter(ExaminationSecuritySettings.exam_id == attempt.exam_id)
        .first()
    )
    is_violation = event_type in VIOLATION_EVENT_TYPES
    if is_violation:
        attempt.violation_count += 1

    max_violations = settings.max_tab_switch_violations if settings else 3
    warning_threshold = settings.warning_threshold if settings else 2
    auto_terminate = settings.auto_submit_on_violation if settings else True
    violation_action = settings.violation_action if settings else "UNDER_REVIEW"
    should_terminate = is_violation and (
        event_type in IMMEDIATE_LOGOUT_EVENT_TYPES
        or (auto_terminate and attempt.violation_count >= max_violations)
    )
    severity = (
        "CRITICAL"
        if should_terminate
        else "WARNING"
        if is_violation or event_type in SUSPICIOUS_EVENT_TYPES
        else "INFO"
    )
    db.add(
        ExaminationActivityLog(
            attempt_id=attempt.id,
            event_type=event_type,
            client_event_id=client_event_id,
            severity=severity,
            details_json=json.dumps(details or {}),
            admin_review_status="PENDING",
        )
    )

    if should_terminate:
        status_name = "DISQUALIFIED" if violation_action == "DISQUALIFY" else "PENDING_REVIEW"
        reason = (
            "Candidate left or switched away from the examination"
            if event_type in IMMEDIATE_LOGOUT_EVENT_TYPES
            else f"Violation threshold reached: {event_type}"
        )
        evaluate_and_finalize_attempt(
            db,
            attempt,
            "SECURITY_DISQUALIFICATION" if violation_action == "DISQUALIFY" else "SECURITY_REVIEW",
        )
        restriction = _active_restriction(db, student.id, attempt.exam_id)
        if restriction:
            restriction.restriction_status = status_name
            restriction.restriction_reason = reason
        else:
            db.add(
                CandidateExamRestriction(
                    student_id=student.id,
                    exam_id=attempt.exam_id,
                    attempt_id=attempt.id,
                    restriction_reason=reason,
                    restriction_status=status_name,
                    is_active=True,
                )
            )

    return {
        "is_violation": is_violation,
        "is_suspicious": event_type in SUSPICIOUS_EVENT_TYPES,
        "violation_count": attempt.violation_count,
        "max_violations": max_violations,
        "warning_threshold": warning_threshold,
        "terminated": should_terminate,
        "status": attempt.status,
        "message": (
            "The examination has been ended after leaving the exam window and is pending administrator review."
            if should_terminate
            and violation_action != "DISQUALIFY"
            and event_type in IMMEDIATE_LOGOUT_EVENT_TYPES
            else "The examination has been ended and is pending administrator review."
            if should_terminate and violation_action != "DISQUALIFY"
            else "The examination has been disqualified by the configured policy."
            if should_terminate
            else None
        ),
    }


@router.get("/profile")
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    stu = _get_student_for_user(db, current_user)
    college = db.query(College).filter(College.id == stu.college_id).first()
    latest_change_request = (
        db.query(StudentProfileChangeRequest)
        .filter(StudentProfileChangeRequest.student_id == stu.id)
        .order_by(StudentProfileChangeRequest.created_at.desc())
        .first()
    )
    return {
        "student_code": stu.student_code,
        "registration_number": stu.registration_number,
        "full_name": stu.full_name,
        "email": stu.email,
        "mobile_number": stu.mobile_number,
        "college_id": stu.college_id,
        "college_name": college.name if college else "",
        "branch": stu.branch,
        "academic_year": stu.academic_year,
        "graduation_year": stu.graduation_year,
        "cgpa": float(stu.cgpa) if stu.cgpa is not None else None,
        "semester": stu.semester,
        "marks_10th": float(stu.marks_10th) if stu.marks_10th is not None else None,
        "marks_12th": float(stu.marks_12th) if stu.marks_12th is not None else None,
        "profile_complete": _student_profile_complete(stu),
        "latest_profile_change": (
            {
                "status": latest_change_request.status,
                "submitted_at": latest_change_request.created_at.isoformat(),
                "reviewed_at": (
                    latest_change_request.reviewed_at.isoformat()
                    if latest_change_request.reviewed_at
                    else None
                ),
                "review_note": latest_change_request.review_note,
            }
            if latest_change_request
            else None
        ),
    }


@router.post("/profile/change-requests", status_code=201)
def request_profile_change(
    payload: StudentProfileChangeRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    student = _get_student_for_user(db, current_user)
    active_attempt = (
        db.query(StudentExaminationAttempt)
        .filter(
            StudentExaminationAttempt.student_id == student.id,
            StudentExaminationAttempt.status == "IN_PROGRESS",
            StudentExaminationAttempt.is_locked == False,
        )
        .first()
    )
    if active_attempt:
        raise HTTPException(
            status_code=409,
            detail="Profile changes cannot be requested during an active examination",
        )

    pending_request = (
        db.query(StudentProfileChangeRequest)
        .filter(
            StudentProfileChangeRequest.student_id == student.id,
            StudentProfileChangeRequest.status == "PENDING",
        )
        .first()
    )
    if pending_request:
        raise HTTPException(
            status_code=409,
            detail="A profile change request is already waiting for administrator review",
        )

    college = (
        db.query(College)
        .filter(College.id == payload.college_id, College.is_active == True)
        .first()
    )
    if not college:
        raise HTTPException(status_code=400, detail="Choose an active college")

    change_request = StudentProfileChangeRequest(
        student_id=student.id,
        proposed_values_json=json.dumps(payload.model_dump(mode="json")),
        status="PENDING",
    )
    db.add(change_request)
    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="REQUEST_STUDENT_PROFILE_CHANGE",
        entity_type="StudentProfileChangeRequest",
        entity_id=str(change_request.id),
        new_values={"proposed_values": payload.model_dump(mode="json")},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A profile change request is already waiting for administrator review",
        ) from exc
    return {
        "request_id": change_request.id,
        "status": change_request.status,
        "message": "Profile changes submitted for administrator approval. Exams are unavailable until review.",
    }


@router.post("/profile/confirm")
def confirm_pre_exam_details(
    payload: StudentPreExamConfirmRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    """Allows candidate to verify/fill their pre-exam form details right before starting."""
    student = _get_student_for_user(db, current_user)
    active_attempt = (
        db.query(StudentExaminationAttempt)
        .filter(
            StudentExaminationAttempt.student_id == student.id,
            StudentExaminationAttempt.status == "IN_PROGRESS",
            StudentExaminationAttempt.is_locked == False,
        )
        .first()
    )
    if active_attempt:
        raise HTTPException(
            status_code=409,
            detail="Candidate details cannot be changed while an attempt is in progress",
        )
    student.full_name = payload.full_name.strip()
    student.mobile_number = payload.mobile_number.strip()
    student.registration_number = payload.registration_number.strip()
    student.branch = payload.branch.strip()
    student.academic_year = payload.academic_year.strip()
    student.graduation_year = payload.graduation_year
    if payload.cgpa is not None:
        student.cgpa = payload.cgpa
    if payload.semester is not None and payload.semester.strip():
        student.semester = payload.semester.strip()
    if payload.marks_10th is not None:
        student.marks_10th = payload.marks_10th
    if payload.marks_12th is not None:
        student.marks_12th = payload.marks_12th
    current_user.full_name = student.full_name
    current_user.mobile = student.mobile_number
    record_audit_log(
        db,
        user_id=current_user.id,
        action="CONFIRM_PRE_EXAM_DETAILS",
        entity_type="Student",
        entity_id=str(student.id),
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Candidate registration number is already assigned in this college",
        ) from exc
    return {"confirmed": True, "profile_complete": _student_profile_complete(student)}


@router.get("/drive")
def get_my_drive(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    stu = _get_student_for_user(db, current_user)
    reg = (
        db.query(StudentDriveRegistration, CampusDrive)
        .join(CampusDrive, StudentDriveRegistration.drive_id == CampusDrive.id)
        .filter(StudentDriveRegistration.student_id == stu.id)
        .order_by(CampusDrive.drive_date.desc())
        .first()
    )
    if not reg:
        return None
    _, drive = reg
    return {
        "id": drive.id,
        "drive_code": drive.drive_code,
        "title": drive.title,
        "description": drive.description,
        "drive_date": drive.drive_date.isoformat(),
        "location": drive.location,
        "eligible_branches": json.loads(drive.eligible_branches_json or "[]"),
        "eligible_years": json.loads(drive.eligible_years_json or "[]"),
        "rounds_config": json.loads(drive.rounds_config_json or "[]"),
        "is_active": drive.is_active,
    }


@router.get("/exams")
def get_my_exams(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    stu = _get_student_for_user(db, current_user)
    rows = (
        db.query(StudentExaminationAssignment, Examination)
        .join(Examination, StudentExaminationAssignment.exam_id == Examination.id)
        .filter(
            StudentExaminationAssignment.student_id == stu.id,
            Examination.is_published == True,
        )
        .order_by(Examination.start_window.asc())
        .all()
    )
    now = utc_now()
    schedule_now = _exam_schedule_now()
    profile_complete = _student_profile_complete(stu)
    profile_review_pending = (
        db.query(StudentProfileChangeRequest.id)
        .filter(
            StudentProfileChangeRequest.student_id == stu.id,
            StudentProfileChangeRequest.status == "PENDING",
        )
        .first()
        is not None
    )
    exams = []
    for assignment, exam in rows:
        paper_key_count = (
            db.query(ExamPaperAnswerKey)
            .filter(ExamPaperAnswerKey.exam_id == exam.id)
            .count()
        )
        has_uploaded_paper = bool(exam.paper_file_name and exam.paper_file_path)
        paper_exam_mode = bool(
            has_uploaded_paper and paper_key_count == exam.total_questions
        )
        paper_setup_required = bool(
            (exam.paper_file_path or paper_key_count) and not paper_exam_mode
        )
        if paper_setup_required:
            if not has_uploaded_paper:
                paper_setup_message = "The administrator must upload the examination paper before candidates can start."
            else:
                paper_setup_message = (
                    f"The administrator must upload a complete answer key in Edit Exam "
                    f"({paper_key_count}/{exam.total_questions} questions)."
                )
        else:
            paper_setup_message = None
        registration_deadline_at = exam.start_window - timedelta(hours=24)
        # Admin assigns students directly, so creation time does not gate exam access.
        registration_eligible = True
        attempt = (
            db.query(StudentExaminationAttempt)
            .filter(StudentExaminationAttempt.assignment_id == assignment.id)
            .order_by(StudentExaminationAttempt.attempt_number.desc())
            .first()
        )
        restriction = _active_restriction(db, stu.id, exam.id)
        latest_restriction = (
            db.query(CandidateExamRestriction)
            .filter(
                CandidateExamRestriction.student_id == stu.id,
                CandidateExamRestriction.exam_id == exam.id,
            )
            .order_by(CandidateExamRestriction.restricted_at.desc())
            .first()
        )
        security_settings = (
            db.query(ExaminationSecuritySettings)
            .filter(ExaminationSecuritySettings.exam_id == exam.id)
            .first()
        )
        if attempt and attempt.status == "IN_PROGRESS" and not attempt.is_locked:
            exam_session = (
                db.query(ExamAttemptSession)
                .filter(
                    ExamAttemptSession.attempt_id == attempt.id,
                    ExamAttemptSession.is_active == True,
                )
                .first()
            )
            idle_timeout = security_settings.session_idle_timeout_seconds if security_settings else 300
            heartbeat_expired = bool(
                exam_session
                and exam_session.last_heartbeat_at + timedelta(seconds=idle_timeout) < now
            )
            if attempt.must_submit_at <= now or heartbeat_expired:
                evaluate_and_finalize_attempt(db, attempt, "TIMER_EXPIRED")
                db.commit()
        retry_after_review = bool(
            attempt
            and attempt.status in {"DISQUALIFIED", "UNDER_REVIEW"}
            and latest_restriction
            and latest_restriction.restriction_status == "RELEASED"
        )

        if restriction:
            status_name = (
                "DISQUALIFIED"
                if restriction.restriction_status == "DISQUALIFIED"
                else "UNDER_REVIEW"
                if restriction.restriction_status == "PENDING_REVIEW"
                else "RESTRICTED"
            )
        elif attempt and attempt.status == "IN_PROGRESS" and not attempt.is_locked:
            status_name = "IN_PROGRESS"
        elif attempt and attempt.status in {"SUBMITTED", "AUTO_SUBMITTED"}:
            status_name = "SUBMITTED"
        elif (
            attempt
            and attempt.status in {"UNDER_REVIEW", "DISQUALIFIED", "EXPIRED"}
            and not retry_after_review
        ):
            status_name = attempt.status
        elif exam.end_window <= schedule_now:
            status_name = "EXPIRED"
        elif exam.start_window <= schedule_now <= exam.end_window and (
            not attempt or retry_after_review
        ):
            status_name = "AVAILABLE"
        else:
            status_name = "ASSIGNED"

        exams.append({
            "assignment_id": assignment.id,
            "exam_id": exam.id,
            "exam_code": exam.exam_code,
            "title": exam.title,
            "description": exam.description,
            "instructions": exam.instructions,
            "duration_minutes": exam.duration_minutes,
            "total_questions": exam.total_questions,
            "paper_available": has_uploaded_paper,
            "paper_exam_mode": paper_exam_mode,
            "paper_setup_required": paper_setup_required,
            "paper_setup_message": paper_setup_message,
            "paper_answer_key_count": paper_key_count,
            "start_window": exam.start_window.isoformat(),
            "end_window": exam.end_window.isoformat(),
            "candidate_id": stu.student_code,
            "assignment_status": assignment.status,
            "status": status_name,
            "attempt_id": attempt.id if attempt else None,
            "can_start": status_name == "IN_PROGRESS" or (
                status_name == "AVAILABLE"
                and profile_complete
                and not profile_review_pending
                and registration_eligible
                and not paper_setup_required
            ),
            "profile_complete": profile_complete,
            "profile_review_pending": profile_review_pending,
            "registration_eligible": registration_eligible,
            "registration_deadline_at": f"{registration_deadline_at.isoformat()}Z",
            "security_settings": {
                "enable_proctoring": security_settings.enable_proctoring if security_settings else True,
                "require_fullscreen": security_settings.require_fullscreen if security_settings else True,
                "max_tab_switch_violations": security_settings.max_tab_switch_violations if security_settings else 3,
                "warning_threshold": security_settings.warning_threshold if security_settings else 2,
                "enable_tab_switch_warning": security_settings.enable_tab_switch_warning if security_settings else True,
                "restrict_copy_paste": security_settings.restrict_copy_paste if security_settings else True,
                "restrict_right_click": security_settings.restrict_right_click if security_settings else True,
                "enable_webcam_monitoring": security_settings.enable_webcam_monitoring if security_settings else False,
                "require_microphone": security_settings.require_microphone if security_settings else False,
                "enable_multiple_face_detection": security_settings.enable_multiple_face_detection if security_settings else True,
            },
        })
    return exams


@router.get("/attempts/{attempt_id}/paper")
def download_attempt_paper(
    attempt_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    student = _get_student_for_user(db, current_user)
    attempt, _ = _get_owned_attempt(db, student, attempt_id, request)
    exam = db.query(Examination).filter(Examination.id == attempt.exam_id).first()
    if not exam or not exam.paper_file_name or not exam.paper_file_path:
        raise HTTPException(status_code=404, detail="No examination paper has been uploaded")

    stored_name = Path(exam.paper_file_path).name
    if stored_name != exam.paper_file_path:
        raise HTTPException(status_code=404, detail="Examination paper not found")
    stored_path = exam_papers.EXAM_PAPER_UPLOAD_DIR / stored_name
    if not stored_path.is_file():
        raise HTTPException(status_code=404, detail="Examination paper file is missing")

    extension = stored_path.suffix.lower()
    if extension in {".xlsx", ".xls"}:
        raise HTTPException(
            status_code=403,
            detail="Excel question papers are rendered inside the examination portal and cannot be downloaded.",
        )
    media_type = exam_papers.EXAM_PAPER_TYPES.get(extension, ("application/octet-stream", b""))[0]
    return FileResponse(stored_path, media_type=media_type, filename=exam.paper_file_name)


@router.get("/interviews")
def get_my_interviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    """Returns ONLY published schedule & instructions; never internal feedback or scores."""
    stu = _get_student_for_user(db, current_user)
    rows = (
        db.query(InterviewSchedule, InterviewRound)
        .join(InterviewRound, InterviewSchedule.round_id == InterviewRound.id)
        .filter(
            InterviewSchedule.student_id == stu.id,
            InterviewSchedule.is_published_to_student == True,
        )
        .order_by(InterviewSchedule.scheduled_start.asc())
        .all()
    )
    return [
        {
            "schedule_id": s.id,
            "round_name": r.round_name,
            "interview_type": r.interview_type,
            "scheduled_start": s.scheduled_start.isoformat(),
            "scheduled_end": s.scheduled_end.isoformat(),
            "mode": s.mode,
            "meeting_link_or_room": s.meeting_link_or_room,
            "student_instructions": s.student_instructions,
            "status": s.status,
        }
        for s, r in rows
    ]


@router.post("/exams/{exam_id}/start")
def start_exam(
    exam_id: int,
    payload: StartExamRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    stu = _get_student_for_user(db, current_user)
    if not payload.consent_given:
        raise HTTPException(status_code=403, detail="Access denied: accept the examination rules before starting")

    assignment = (
        db.query(StudentExaminationAssignment)
        .filter(
            StudentExaminationAssignment.exam_id == exam_id,
            StudentExaminationAssignment.student_id == stu.id,
        )
        .first()
    )
    if not assignment:
        raise HTTPException(status_code=403, detail="Access denied: you are not assigned to this examination")

    exam = db.query(Examination).filter(Examination.id == exam_id, Examination.is_published == True).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found or not published")

    paper_answer_keys = (
        db.query(ExamPaperAnswerKey)
        .filter(ExamPaperAnswerKey.exam_id == exam.id)
        .order_by(ExamPaperAnswerKey.question_number.asc())
        .all()
    )
    if paper_answer_keys and not exam.paper_file_path:
        raise HTTPException(status_code=409, detail="Upload the question paper before starting this paper-based exam")
    if exam.paper_file_path and len(paper_answer_keys) != exam.total_questions:
        raise HTTPException(
            status_code=409,
            detail=(
                f"This uploaded-paper exam needs a complete answer key before it can start "
                f"({len(paper_answer_keys)}/{exam.total_questions} questions). "
                "Ask the administrator to edit the exam and upload the answer key."
            ),
        )
    paper_exam_mode = bool(exam.paper_file_path)

    now = utc_now()
    schedule_now = _exam_schedule_now()

    sec = (
        db.query(ExaminationSecuritySettings)
        .filter(ExaminationSecuritySettings.exam_id == exam.id)
        .first()
    )

    existing_attempt = (
        db.query(StudentExaminationAttempt)
        .filter(StudentExaminationAttempt.assignment_id == assignment.id)
        .order_by(StudentExaminationAttempt.attempt_number.desc())
        .first()
    )
    restriction = _active_restriction(db, stu.id, exam.id)
    if restriction:
        raise HTTPException(
            status_code=403,
            detail=f"Access denied: examination access is restricted ({restriction.restriction_status.lower()})",
        )

    latest_restriction = (
        db.query(CandidateExamRestriction)
        .filter(
            CandidateExamRestriction.student_id == stu.id,
            CandidateExamRestriction.exam_id == exam.id,
        )
        .order_by(CandidateExamRestriction.restricted_at.desc())
        .first()
    )
    retry_after_review = bool(
        existing_attempt
        and existing_attempt.status in {"DISQUALIFIED", "UNDER_REVIEW"}
        and latest_restriction
        and latest_restriction.restriction_status == "RELEASED"
    )
    if assignment.status not in {"ASSIGNED", "IN_PROGRESS"} and not retry_after_review:
        raise HTTPException(
            status_code=403,
            detail=f"Access denied: examination assignment is {assignment.status.lower()}",
        )

    if existing_attempt:
        if existing_attempt.status == "IN_PROGRESS" and not existing_attempt.is_locked:
            attempt, exam_session = _get_owned_attempt(db, stu, existing_attempt.id, request)
            exam_session.last_heartbeat_at = now
            db.commit()
            session_token = request.headers.get(EXAM_SESSION_HEADER)
        elif retry_after_review:
            attempt = None
        else:
            raise HTTPException(
                status_code=403,
                detail=f"Access denied: this examination attempt is {existing_attempt.status.lower()}",
            )
    else:
        attempt = None

    if attempt is None:
        pending_profile_request = (
            db.query(StudentProfileChangeRequest.id)
            .filter(
                StudentProfileChangeRequest.student_id == stu.id,
                StudentProfileChangeRequest.status == "PENDING",
            )
            .first()
        )
        if pending_profile_request:
            raise HTTPException(
                status_code=403,
                detail="Access denied: your profile update is pending administrator approval",
            )
        if not _student_profile_complete(stu):
            raise HTTPException(
                status_code=403,
                detail="Complete your candidate profile (name, phone, college, branch) before starting",
            )
        # Registration deadline gate removed — admin controls assignment directly.
        if schedule_now < exam.start_window or schedule_now >= exam.end_window:
            raise HTTPException(status_code=403, detail="Examination is not currently available")
        if sec and payload.is_mobile and not sec.allow_mobile_exam:
            raise HTTPException(
                status_code=403,
                detail="Mobile examination is disabled for this test. Please use a desktop/approved browser.",
            )
        if (
            sec
            and sec.enable_proctoring
            and sec.enable_webcam_monitoring
            and not payload.camera_permission_granted
        ):
            raise HTTPException(status_code=403, detail="Camera permission is required for this examination")
        if (
            sec
            and sec.enable_proctoring
            and sec.require_microphone
            and not payload.microphone_permission_granted
        ):
            raise HTTPException(status_code=403, detail="Microphone permission is required for this examination")

        other_active_session = (
            db.query(ExamAttemptSession)
            .filter(
                ExamAttemptSession.student_id == stu.id,
                ExamAttemptSession.is_active == True,
            )
            .first()
        )
        if other_active_session:
            raise HTTPException(
                status_code=409,
                detail="Access denied: another active examination session already exists for this Candidate ID",
            )

        must_submit_at = min(now + timedelta(minutes=exam.duration_minutes), exam.end_window)
        attempt = StudentExaminationAttempt(
            assignment_id=assignment.id,
            exam_id=exam.id,
            student_id=stu.id,
            attempt_number=existing_attempt.attempt_number + 1 if existing_attempt else 1,
            status="IN_PROGRESS",
            started_at=now,
            must_submit_at=must_submit_at,
            client_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )
        db.add(attempt)
        db.flush()

        assignment.status = "IN_PROGRESS"
        if not paper_exam_mode:
            generate_random_paper_for_attempt(db, exam, attempt.id)

        session_token = secrets.token_urlsafe(32)
        db.add(
            ExamAttemptSession(
                attempt_id=attempt.id,
                student_id=stu.id,
                token_hash=_session_token_hash(session_token),
                last_heartbeat_at=now,
                is_active=True,
            )
        )
        if sec and sec.enable_proctoring and sec.enable_webcam_monitoring:
            db.add(
                ProctoringSession(
                    attempt_id=attempt.id,
                    consent_given=True,
                    webcam_verified=payload.camera_permission_granted,
                )
            )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            active_session = (
                db.query(ExamAttemptSession)
                .filter(
                    ExamAttemptSession.student_id == stu.id,
                    ExamAttemptSession.is_active == True,
                )
                .first()
            )
            if active_session:
                raise HTTPException(
                    status_code=409,
                    detail="Access denied: another active examination session already exists for this Candidate ID",
                )
            raise

    remaining_seconds = max(0, int((attempt.must_submit_at - utc_now()).total_seconds()))
    return {
        "attempt_id": attempt.id,
        "exam_session_token": session_token,
        "candidate_id": stu.student_code,
        "exam_code": exam.exam_code,
        "paper_exam_mode": paper_exam_mode,
        "started_at": attempt.started_at.isoformat(),
        "must_submit_at": attempt.must_submit_at.isoformat(),
        "remaining_seconds": remaining_seconds,
        "security_settings": {
            "enable_proctoring": sec.enable_proctoring if sec else True,
            "require_fullscreen": sec.require_fullscreen if sec else True,
            "max_tab_switch_violations": sec.max_tab_switch_violations if sec else 3,
            "warning_threshold": sec.warning_threshold if sec else 2,
            "enable_tab_switch_warning": sec.enable_tab_switch_warning if sec else True,
            "auto_submit_on_violation": sec.auto_submit_on_violation if sec else True,
            "violation_action": sec.violation_action if sec else "UNDER_REVIEW",
            "restrict_copy_paste": sec.restrict_copy_paste if sec else True,
            "restrict_right_click": sec.restrict_right_click if sec else True,
            "enable_webcam_monitoring": sec.enable_webcam_monitoring if sec else False,
            "require_microphone": sec.require_microphone if sec else False,
            "enable_multiple_face_detection": sec.enable_multiple_face_detection if sec else True,
            "allow_mobile_exam": sec.allow_mobile_exam if sec else False,
            "session_idle_timeout_seconds": sec.session_idle_timeout_seconds if sec else 300,
        },
    }


@router.get("/attempts/{attempt_id}/questions")
def get_attempt_questions(
    attempt_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    """Returns persisted randomized questions and shuffled options WITHOUT is_correct."""
    stu = _get_student_for_user(db, current_user)
    attempt, _ = _get_owned_attempt(db, stu, attempt_id, request)
    now = utc_now()
    remaining_seconds = max(0, int((attempt.must_submit_at - now).total_seconds()))
    exam = db.query(Examination).filter(Examination.id == attempt.exam_id).first()
    paper_answer_keys = (
        db.query(ExamPaperAnswerKey)
        .filter(ExamPaperAnswerKey.exam_id == attempt.exam_id)
        .order_by(ExamPaperAnswerKey.question_number.asc())
        .all()
    )
    if paper_answer_keys and exam and exam.paper_file_path:
        paper_answers = {
            answer.question_number: answer
            for answer in db.query(StudentPaperAnswer)
            .filter(StudentPaperAnswer.attempt_id == attempt.id)
            .all()
        }
        has_structured_questions = any(
            bool(key.question_text and (key.option_a or key.option_b or key.option_c or key.option_d))
            for key in paper_answer_keys
        )
        return {
            "attempt_id": attempt.id,
            "remaining_seconds": remaining_seconds,
            "paper_exam_mode": True,
            "has_structured_questions": has_structured_questions,
            "paper_questions": [
                {
                    "question_number": key.question_number,
                    "question_text": key.question_text,
                    "option_a": key.option_a,
                    "option_b": key.option_b,
                    "option_c": key.option_c,
                    "option_d": key.option_d,
                    "marks": float(key.marks),
                    "negative_marks": float(key.negative_marks),
                    "selected_option": (
                        paper_answers[key.question_number].selected_option
                        if key.question_number in paper_answers
                        else None
                    ),
                    "is_marked_for_review": (
                        paper_answers[key.question_number].is_marked_for_review
                        if key.question_number in paper_answers
                        else False
                    ),
                }
                for key in paper_answer_keys
            ],
            "questions": [],
        }

    aqs = (
        db.query(AttemptQuestion)
        .filter(AttemptQuestion.attempt_id == attempt.id)
        .order_by(AttemptQuestion.question_order.asc())
        .all()
    )
    saved_answers = {
        a.attempt_question_id: a
        for a in db.query(StudentAnswer).filter(StudentAnswer.attempt_id == attempt.id).all()
    }

    questions_out: list[StudentQuestionOut] = []
    for aq in aqs:
        q = db.query(Question).filter(Question.id == aq.question_id).first()
        cat = db.query(ExaminationCategory).filter(ExaminationCategory.id == q.category_id).first()
        opt_by_id = {o.id: o for o in q.options}
        ordered_ids = json.loads(aq.option_order_json)

        options_out: list[StudentOptionOut] = []
        for idx, oid in enumerate(ordered_ids):
            opt = opt_by_id.get(oid)
            if opt:
                options_out.append(
                    StudentOptionOut(
                        option_id=opt.id,
                        option_label=["A", "B", "C", "D"][idx] if idx < 4 else opt.option_label,
                        option_text=opt.option_text,
                    )
                )

        ans = saved_answers.get(aq.id)
        questions_out.append(
            StudentQuestionOut(
                attempt_question_id=aq.id,
                question_order=aq.question_order,
                category_name=cat.name if cat else "General",
                question_text=q.question_text,
                marks=float(q.marks),
                negative_marks=float(q.negative_marks),
                options=options_out,
                selected_option_id=ans.selected_option_id if ans else None,
                is_marked_for_review=ans.is_marked_for_review if ans else False,
            )
        )

    return {
        "attempt_id": attempt.id,
        "remaining_seconds": remaining_seconds,
        "paper_exam_mode": False,
        "questions": [q.model_dump() for q in questions_out],
    }


@router.post("/attempts/{attempt_id}/heartbeat")
def exam_heartbeat(
    attempt_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    stu = _get_student_for_user(db, current_user)
    attempt, exam_session = _get_owned_attempt(db, stu, attempt_id, request)
    exam_session.last_heartbeat_at = utc_now()
    db.commit()
    return {
        "active": True,
        "remaining_seconds": max(
            0, int((attempt.must_submit_at - utc_now()).total_seconds())
        ),
    }


@router.post("/attempts/{attempt_id}/face-check")
def check_candidate_face(
    attempt_id: int,
    payload: FaceFrameRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    stu = _get_student_for_user(db, current_user)
    attempt, exam_session = _get_owned_attempt(db, stu, attempt_id, request)
    settings = (
        db.query(ExaminationSecuritySettings)
        .filter(ExaminationSecuritySettings.exam_id == attempt.exam_id)
        .first()
    )
    if not settings or not settings.enable_proctoring or not settings.enable_webcam_monitoring:
        raise HTTPException(status_code=403, detail="Camera monitoring is not enabled for this examination")
    proctoring_session = (
        db.query(ProctoringSession)
        .filter(ProctoringSession.attempt_id == attempt.id)
        .first()
    )
    if not proctoring_session or not proctoring_session.consent_given:
        raise HTTPException(status_code=403, detail="Access denied: candidate camera consent is required")

    try:
        import cv2
        import numpy as np
        image_bytes = base64.b64decode(payload.image_data, validate=True)
    except (ValueError, TypeError, binascii.Error) as exc:
        raise HTTPException(status_code=400, detail="Invalid camera frame") from exc
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="Camera face detection is unavailable") from exc

    if len(image_bytes) > 256_000:
        raise HTTPException(status_code=413, detail="Camera frame exceeds the permitted size")
    encoded = np.frombuffer(image_bytes, dtype=np.uint8)
    frame = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(status_code=400, detail="Invalid camera frame")

    height, width = frame.shape[:2]
    if width > 640:
        frame = cv2.resize(frame, (640, max(1, int(height * 640 / width))))
    gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    if cascade.empty():
        raise HTTPException(status_code=503, detail="Camera face detection model is unavailable")
    faces = cascade.detectMultiScale(
        gray_frame,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(40, 40),
    )
    face_count = len(faces)

    db.add(
        ProctoringEvent(
            proctoring_session_id=proctoring_session.id,
            event_type="FACE_CHECK",
            face_count=face_count,
            metadata_json=json.dumps(
                {"processor": "opencv_haar", "frame_stored": False}
            ),
        )
    )
    exam_session.last_heartbeat_at = utc_now()
    event_outcome = None
    if face_count == 0:
        event_outcome = _record_violation(
            db, stu, attempt, "FACE_NOT_DETECTED", {"detector": "opencv_haar"}
        )
    elif face_count > 1 and settings.enable_multiple_face_detection:
        event_outcome = _record_violation(
            db,
            stu,
            attempt,
            "MULTIPLE_FACES",
            {"detector": "opencv_haar", "face_count": face_count},
        )

    db.commit()
    return {
        "face_count": face_count,
        "warning": event_outcome is not None,
        "violation_count": attempt.violation_count,
        "terminated": bool(event_outcome and event_outcome["terminated"]),
        "message": event_outcome["message"] if event_outcome else None,
    }


@router.post("/attempts/{attempt_id}/answers")
def save_answer(
    attempt_id: int,
    payload: SaveAnswerRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    stu = _get_student_for_user(db, current_user)
    attempt, exam_session = _get_owned_attempt(db, stu, attempt_id, request)

    now = utc_now()

    aq = (
        db.query(AttemptQuestion)
        .filter(
            AttemptQuestion.id == payload.attempt_question_id,
            AttemptQuestion.attempt_id == attempt.id,
        )
        .first()
    )
    if not aq:
        raise HTTPException(status_code=404, detail="Question does not belong to this attempt")

    if payload.selected_option_id is not None:
        valid_opt = (
            db.query(QuestionOption)
            .filter(
                QuestionOption.id == payload.selected_option_id,
                QuestionOption.question_id == aq.question_id,
            )
            .first()
        )
        if not valid_opt:
            raise HTTPException(status_code=400, detail="Invalid option selected")

    ans = (
        db.query(StudentAnswer)
        .filter(
            StudentAnswer.attempt_id == attempt.id,
            StudentAnswer.attempt_question_id == aq.id,
        )
        .first()
    )
    if not ans:
        ans = StudentAnswer(
            attempt_id=attempt.id,
            attempt_question_id=aq.id,
        )
        db.add(ans)

    ans.selected_option_id = payload.selected_option_id
    ans.is_marked_for_review = payload.is_marked_for_review
    ans.answered_at = now if payload.selected_option_id else None
    exam_session.last_heartbeat_at = now
    db.commit()
    return {"saved": True}


@router.post("/attempts/{attempt_id}/paper-answers")
def save_paper_answer(
    attempt_id: int,
    payload: SavePaperAnswerRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    student = _get_student_for_user(db, current_user)
    attempt, exam_session = _get_owned_attempt(db, student, attempt_id, request)
    exam = db.query(Examination).filter(Examination.id == attempt.exam_id).first()
    answer_key = (
        db.query(ExamPaperAnswerKey)
        .filter(
            ExamPaperAnswerKey.exam_id == attempt.exam_id,
            ExamPaperAnswerKey.question_number == payload.question_number,
        )
        .first()
    )
    if not exam or not exam.paper_file_path or not answer_key:
        raise HTTPException(status_code=404, detail="Question does not belong to this paper-based exam")

    now = utc_now()
    answer = (
        db.query(StudentPaperAnswer)
        .filter(
            StudentPaperAnswer.attempt_id == attempt.id,
            StudentPaperAnswer.question_number == payload.question_number,
        )
        .first()
    )
    if not answer:
        answer = StudentPaperAnswer(
            attempt_id=attempt.id,
            question_number=payload.question_number,
        )
        db.add(answer)
    answer.selected_option = payload.selected_option
    answer.is_marked_for_review = payload.is_marked_for_review
    answer.answered_at = now if payload.selected_option else None
    exam_session.last_heartbeat_at = now
    db.commit()
    return {"saved": True}


@router.post("/attempts/{attempt_id}/submit")
def submit_attempt(
    attempt_id: int,
    payload: SubmitExamRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    """
    Evaluates answers strictly on the backend and returns ONLY the confirmation message.
    Never returns marks, correct answers, or pass/fail status.
    """
    stu = _get_student_for_user(db, current_user)
    attempt, _ = _get_owned_attempt(db, stu, attempt_id, request)
    if payload.submission_type != "MANUAL":
        raise HTTPException(status_code=400, detail="Submission type is controlled by the server")
    evaluate_and_finalize_attempt(db, attempt, "MANUAL")
    db.commit()

    return {"submitted": True, "message": SUBMISSION_CONFIRMATION}


@router.get("/attempts/{attempt_id}/paper-result")
def get_paper_attempt_result(
    attempt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    """Results and answer keys are confidential to Diaspark HR / Admin / Examiners."""
    raise HTTPException(
        status_code=403,
        detail="Examination results and answer keys are confidential and visible only to Diaspark administrators.",
    )


@router.post("/attempts/{attempt_id}/activity")
async def log_exam_activity(
    attempt_id: int,
    payload: ActivityLogRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    stu = _get_student_for_user(db, current_user)
    if payload.event_id:
        completed_attempt = (
            db.query(StudentExaminationAttempt)
            .filter(
                StudentExaminationAttempt.id == attempt_id,
                StudentExaminationAttempt.student_id == stu.id,
                StudentExaminationAttempt.status != "IN_PROGRESS",
            )
            .first()
        )
        if completed_attempt:
            recorded_event = (
                db.query(ExaminationActivityLog)
                .filter(
                    ExaminationActivityLog.attempt_id == completed_attempt.id,
                    ExaminationActivityLog.client_event_id == payload.event_id,
                )
                .first()
            )
            if recorded_event:
                completed_settings = (
                    db.query(ExaminationSecuritySettings)
                    .filter(
                        ExaminationSecuritySettings.exam_id == completed_attempt.exam_id
                    )
                    .first()
                )
                status_message = {
                    "DISQUALIFIED": "The examination has been disqualified by the configured policy.",
                    "UNDER_REVIEW": "The examination has been ended and is pending administrator review.",
                    "EXPIRED": "The examination session has expired.",
                }.get(completed_attempt.status, "The examination session is no longer active.")
                return {
                    "is_violation": payload.event_type in VIOLATION_EVENT_TYPES,
                    "is_suspicious": payload.event_type in SUSPICIOUS_EVENT_TYPES,
                    "violation_count": completed_attempt.violation_count,
                    "max_violations": completed_settings.max_tab_switch_violations if completed_settings else 3,
                    "warning_threshold": completed_settings.warning_threshold if completed_settings else 2,
                    "terminated": True,
                    "status": completed_attempt.status,
                    "message": status_message,
                    "auto_submitted": True,
                }

    attempt, _ = _get_owned_attempt(db, stu, attempt_id, request)
    settings = (
        db.query(ExaminationSecuritySettings)
        .filter(ExaminationSecuritySettings.exam_id == attempt.exam_id)
        .first()
    )
    if settings and not settings.enable_proctoring:
        raise HTTPException(status_code=403, detail="Proctoring is disabled for this examination")
    outcome = _record_violation(
        db,
        stu,
        attempt,
        payload.event_type,
        payload.details,
        payload.event_id,
    )
    db.commit()

    await ws_manager.broadcast_event(
        {
            "attempt_id": attempt.id,
            "student_name": stu.full_name,
            "event_type": payload.event_type,
            "severity": "CRITICAL" if outcome["terminated"] else "WARNING" if outcome["is_violation"] else "INFO",
            "violation_count": attempt.violation_count,
            "occurred_at": utc_now().isoformat(),
        }
    )

    return {**outcome, "auto_submitted": outcome["terminated"]}


@router.post("/attempts/{attempt_id}/proctoring")
def log_proctoring_event(
    attempt_id: int,
    payload: ProctoringCheckRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("STUDENT")),
):
    stu = _get_student_for_user(db, current_user)
    attempt, _ = _get_owned_attempt(db, stu, attempt_id, request)
    settings = (
        db.query(ExaminationSecuritySettings)
        .filter(ExaminationSecuritySettings.exam_id == attempt.exam_id)
        .first()
    )
    if settings and not settings.enable_proctoring:
        raise HTTPException(status_code=403, detail="Proctoring is disabled for this examination")
    ps = db.query(ProctoringSession).filter(ProctoringSession.attempt_id == attempt.id).first()
    if not ps or not ps.consent_given or not ps.webcam_verified:
        raise HTTPException(status_code=403, detail="Access denied: camera consent and verification are required")

    db.add(
        ProctoringEvent(
            proctoring_session_id=ps.id,
            event_type=payload.event_type,
            face_count=None,
            confidence_score=None,
            metadata_json=json.dumps(payload.metadata or {}),
        )
    )
    db.commit()
    return {"recorded": True}
