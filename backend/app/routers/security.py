import csv
import io
import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.auth import User
from app.models.examination import (
    Examination,
    StudentExaminationAssignment,
    StudentExaminationAttempt,
)
from app.models.recruitment import Student
from app.models.security import (
    CandidateExamRestriction,
    ExaminationActivityLog,
    ExaminationSecuritySettings,
)
from app.schemas.common import RestrictionReviewRequest, SecuritySettingsUpdate
from app.security.dependencies import get_assigned_exam_ids, require_roles
from app.services.audit_service import record_audit_log
from app.services.evaluator import evaluate_and_finalize_attempt
from app.database.session import utc_now

router = APIRouter(prefix="/api/admin/security", tags=["Security & Proctoring"])


@router.get("/events")
def list_security_events(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = (
        db.query(ExaminationActivityLog, StudentExaminationAttempt, Student)
        .join(StudentExaminationAttempt, ExaminationActivityLog.attempt_id == StudentExaminationAttempt.id)
        .join(Student, StudentExaminationAttempt.student_id == Student.id)
        .order_by(ExaminationActivityLog.occurred_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": log.id,
            "attempt_id": att.id,
            "student_name": stu.full_name,
            "candidate_id": stu.student_code,
            "event_type": log.event_type,
            "severity": log.severity,
            "details_json": log.details_json,
            "admin_review_status": log.admin_review_status,
            "occurred_at": log.occurred_at.isoformat(),
        }
        for log, att, stu in rows
    ]


@router.get("/events/export")
def export_security_events(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = (
        db.query(ExaminationActivityLog, StudentExaminationAttempt, Student, Examination)
        .join(StudentExaminationAttempt, ExaminationActivityLog.attempt_id == StudentExaminationAttempt.id)
        .join(Student, StudentExaminationAttempt.student_id == Student.id)
        .join(Examination, StudentExaminationAttempt.exam_id == Examination.id)
        .order_by(ExaminationActivityLog.occurred_at.desc())
        .limit(10_000)
        .all()
    )
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        [
            "candidate_id",
            "candidate_name",
            "exam_code",
            "exam_title",
            "attempt_id",
            "event_type",
            "severity",
            "details",
            "admin_review_status",
            "occurred_at",
        ]
    )
    for event, attempt, student, exam in rows:
        writer.writerow(
            [
                student.student_code,
                student.full_name,
                exam.exam_code,
                exam.title,
                str(attempt.id),
                event.event_type,
                event.severity,
                event.details_json or "",
                event.admin_review_status,
                event.occurred_at.isoformat(),
            ]
        )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="exam-security-events.csv"'},
    )


@router.get("/live-attempts")
def list_live_attempts(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = (
        db.query(StudentExaminationAttempt, Student, Examination)
        .join(Student, StudentExaminationAttempt.student_id == Student.id)
        .join(Examination, StudentExaminationAttempt.exam_id == Examination.id)
        .filter(StudentExaminationAttempt.status == "IN_PROGRESS")
        .order_by(StudentExaminationAttempt.started_at.desc())
        .all()
    )
    return [
        {
            "attempt_id": att.id,
            "student_name": stu.full_name,
            "student_code": stu.student_code,
            "exam_title": ex.title,
            "started_at": att.started_at.isoformat(),
            "violation_count": att.violation_count,
        }
        for att, stu, ex in rows
    ]


@router.get("/restrictions")
def list_candidate_restrictions(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = (
        db.query(CandidateExamRestriction, Student, Examination)
        .join(Student, CandidateExamRestriction.student_id == Student.id)
        .join(Examination, CandidateExamRestriction.exam_id == Examination.id)
        .order_by(CandidateExamRestriction.restricted_at.desc())
        .limit(200)
        .all()
    )
    return [
        {
            "id": restriction.id,
            "attempt_id": restriction.attempt_id,
            "student_id": student.id,
            "candidate_id": student.student_code,
            "student_name": student.full_name,
            "exam_id": exam.id,
            "exam_code": exam.exam_code,
            "exam_title": exam.title,
            "reason": restriction.restriction_reason,
            "status": restriction.restriction_status,
            "is_active": restriction.is_active,
            "restricted_at": restriction.restricted_at.isoformat(),
            "review_note": restriction.review_note,
        }
        for restriction, student, exam in rows
    ]


@router.get("/attempts/{attempt_id}")
def get_attempt_security_events(
    attempt_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    logs = (
        db.query(ExaminationActivityLog)
        .filter(ExaminationActivityLog.attempt_id == attempt_id)
        .order_by(ExaminationActivityLog.occurred_at.asc())
        .all()
    )
    return [
        {
            "id": l.id,
            "event_type": l.event_type,
            "severity": l.severity,
            "details_json": l.details_json,
            "admin_review_status": l.admin_review_status,
            "occurred_at": l.occurred_at.isoformat(),
        }
        for l in logs
    ]


@router.post("/attempts/{attempt_id}/force-submit")
def force_submit_attempt(
    attempt_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    attempt = db.query(StudentExaminationAttempt).filter(StudentExaminationAttempt.id == attempt_id).first()
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")
    evaluate_and_finalize_attempt(db, attempt, "ADMIN_FORCED")
    record_audit_log(db, user_id=actor.id, action="FORCE_SUBMIT_ATTEMPT", entity_type="StudentExaminationAttempt", entity_id=str(attempt_id))
    db.commit()
    return {"message": "Attempt force-submitted and evaluated"}


@router.get("/settings/{exam_id}")
def get_security_settings(
    exam_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    if (
        current_user.role
        and current_user.role.name == "EXAMINER"
        and exam_id not in get_assigned_exam_ids(db, current_user)
    ):
        raise HTTPException(status_code=403, detail="Examiner can only view proctoring settings for assigned exams")
    sec = db.query(ExaminationSecuritySettings).filter(ExaminationSecuritySettings.exam_id == exam_id).first()
    if not sec:
        sec = ExaminationSecuritySettings(exam_id=exam_id)
        db.add(sec)
        db.commit()
    return {
        "enable_proctoring": sec.enable_proctoring,
        "require_fullscreen": sec.require_fullscreen,
        "max_tab_switch_violations": sec.max_tab_switch_violations,
        "warning_threshold": sec.warning_threshold,
        "violation_action": sec.violation_action,
        "session_idle_timeout_seconds": sec.session_idle_timeout_seconds,
        "enable_tab_switch_warning": sec.enable_tab_switch_warning,
        "auto_submit_on_violation": sec.auto_submit_on_violation,
        "restrict_copy_paste": sec.restrict_copy_paste,
        "restrict_right_click": sec.restrict_right_click,
        "enable_webcam_monitoring": sec.enable_webcam_monitoring,
        "require_microphone": sec.require_microphone,
        "enable_multiple_face_detection": sec.enable_multiple_face_detection,
        "enable_screen_monitoring": sec.enable_screen_monitoring,
        "allow_mobile_exam": sec.allow_mobile_exam,
        "require_secure_browser": sec.require_secure_browser,
        "single_session_only": sec.single_session_only,
    }


@router.put("/settings/{exam_id}")
def update_security_settings(
    exam_id: int,
    payload: SecuritySettingsUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    if payload.warning_threshold >= payload.max_tab_switch_violations:
        raise HTTPException(
            status_code=400,
            detail="Final warning threshold must be lower than the violation limit",
        )
    sec = db.query(ExaminationSecuritySettings).filter(ExaminationSecuritySettings.exam_id == exam_id).first()
    if not sec:
        sec = ExaminationSecuritySettings(exam_id=exam_id)
        db.add(sec)
    for k, v in payload.model_dump().items():
        setattr(sec, k, v)
    record_audit_log(db, user_id=actor.id, action="UPDATE_SECURITY_SETTINGS", entity_type="Examination", entity_id=str(exam_id), new_values=payload.model_dump())
    db.commit()
    return {"message": "Security settings updated"}


@router.put("/attempts/{attempt_id}/review")
def review_attempt_restriction(
    attempt_id: int,
    payload: RestrictionReviewRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    attempt = (
        db.query(StudentExaminationAttempt)
        .filter(StudentExaminationAttempt.id == attempt_id)
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")

    assignment = (
        db.query(StudentExaminationAssignment)
        .filter(StudentExaminationAssignment.id == attempt.assignment_id)
        .first()
    )
    restriction = (
        db.query(CandidateExamRestriction)
        .filter(
            CandidateExamRestriction.attempt_id == attempt.id,
            CandidateExamRestriction.is_active == True,
        )
        .first()
    )

    if payload.decision == "DISQUALIFY":
        if attempt.status == "IN_PROGRESS" and not attempt.is_locked:
            evaluate_and_finalize_attempt(db, attempt, "SECURITY_DISQUALIFICATION")
        else:
            attempt.status = "DISQUALIFIED"
            attempt.is_locked = True
            attempt.submitted_at = attempt.submitted_at or utc_now()
        if assignment:
            assignment.status = "DISQUALIFIED"
        if restriction:
            restriction.restriction_status = "DISQUALIFIED"
        else:
            db.add(
                CandidateExamRestriction(
                    student_id=attempt.student_id,
                    exam_id=attempt.exam_id,
                    attempt_id=attempt.id,
                    restriction_reason=payload.review_note or "Manually disqualified by an administrator",
                    restriction_status="DISQUALIFIED",
                    is_active=True,
                )
            )
    else:
        if not restriction:
            raise HTTPException(status_code=404, detail="Active restriction not found")
        restriction.restriction_status = "RELEASED"
        restriction.is_active = False
        restriction.reviewed_by = actor.id
        restriction.reviewed_at = utc_now()
        restriction.review_note = payload.review_note
        if assignment:
            assignment.status = "ASSIGNED"

    reviewed_restriction = (
        db.query(CandidateExamRestriction)
        .filter(CandidateExamRestriction.attempt_id == attempt.id)
        .order_by(CandidateExamRestriction.restricted_at.desc())
        .first()
    )
    if reviewed_restriction:
        reviewed_restriction.reviewed_by = actor.id
        reviewed_restriction.reviewed_at = utc_now()
        reviewed_restriction.review_note = payload.review_note

    db.query(ExaminationActivityLog).filter(
        ExaminationActivityLog.attempt_id == attempt.id
    ).update({"admin_review_status": "REVIEWED"})
    record_audit_log(
        db,
        user_id=actor.id,
        action=f"EXAM_ATTEMPT_{payload.decision}",
        entity_type="StudentExaminationAttempt",
        entity_id=str(attempt.id),
        new_values={"decision": payload.decision, "review_note": payload.review_note},
    )
    db.commit()
    return {"message": f"Attempt {payload.decision.lower()} decision recorded"}
