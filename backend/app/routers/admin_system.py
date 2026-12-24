from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database.session import get_db, utc_now
from app.database.seed import ensure_rbac_configuration
from app.models.audit import AuditLog
from app.models.auth import Role, User, UserSession
from app.models.examination import (
    ExamExaminerAssignment,
    Examination,
    ExaminationResult,
    StudentExaminationAssignment,
    StudentExaminationAttempt,
)
from app.models.interview import InterviewEvaluation, InterviewRound, InterviewSchedule, Interviewer
from app.models.recruitment import CampusDrive, College, Student, StudentDriveRegistration
from app.schemas.common import EmployeeCreate, EmployeeToggle
from app.security.dependencies import get_assigned_exam_ids, require_roles
from app.security.password import hash_password
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/admin", tags=["Analytics, Employees & Audit Logs"])


def _dashboard_percentage(value: Decimal) -> float:
    return max(0.0, float(value))


@router.get("/analytics/dashboard")
def analytics_dashboard(
    drive_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    role_name = current_user.role.name if current_user.role else None
    assigned_exam_ids = get_assigned_exam_ids(db, current_user) if role_name == "EXAMINER" else None

    total_students = db.query(Student).count()
    total_colleges = db.query(College).filter(College.is_active == True).count()
    active_drives = db.query(CampusDrive).filter(CampusDrive.is_active == True).count()
    total_exams = (
        len(assigned_exam_ids)
        if assigned_exam_ids is not None
        else db.query(Examination).count()
    )

    ongoing_q = db.query(StudentExaminationAttempt).filter(StudentExaminationAttempt.status == "IN_PROGRESS")
    submitted_q = db.query(StudentExaminationAssignment).filter(
        StudentExaminationAssignment.status.in_(
            ["SUBMITTED", "AUTO_SUBMITTED", "UNDER_REVIEW", "DISQUALIFIED", "EXPIRED"]
        )
    )
    pending_q = db.query(StudentExaminationAssignment).filter(StudentExaminationAssignment.status == "ASSIGNED")
    if assigned_exam_ids is not None:
        if assigned_exam_ids:
            ongoing_q = ongoing_q.filter(StudentExaminationAttempt.exam_id.in_(assigned_exam_ids))
            submitted_q = submitted_q.filter(StudentExaminationAssignment.exam_id.in_(assigned_exam_ids))
            pending_q = pending_q.filter(StudentExaminationAssignment.exam_id.in_(assigned_exam_ids))
        else:
            ongoing_q = ongoing_q.filter(False)
            submitted_q = submitted_q.filter(False)
            pending_q = pending_q.filter(False)

    ongoing_exams = ongoing_q.count()
    submitted_exams = submitted_q.count()
    pending_exams = pending_q.count()

    res_q = (
        db.query(ExaminationResult, StudentExaminationAttempt, Student, College, Examination, CampusDrive)
        .join(StudentExaminationAttempt, ExaminationResult.attempt_id == StudentExaminationAttempt.id)
        .join(Student, StudentExaminationAttempt.student_id == Student.id)
        .join(College, Student.college_id == College.id)
        .join(Examination, StudentExaminationAttempt.exam_id == Examination.id)
        .join(CampusDrive, Examination.drive_id == CampusDrive.id)
    )
    if assigned_exam_ids is not None:
        res_q = res_q.filter(Examination.id.in_(assigned_exam_ids)) if assigned_exam_ids else res_q.filter(False)
    if drive_id:
        res_q = res_q.filter(CampusDrive.id == drive_id)
    if start_date:
        res_q = res_q.filter(ExaminationResult.evaluated_at >= start_date)
    if end_date:
        res_q = res_q.filter(ExaminationResult.evaluated_at <= f"{end_date} 23:59:59")

    eval_rows = res_q.all()
    passed_students = sum(1 for r, *_ in eval_rows if r.pass_fail_status == "PASS")
    failed_students = sum(1 for r, *_ in eval_rows if r.pass_fail_status == "FAIL")
    percentages = [_dashboard_percentage(r.percentage) for r, *_ in eval_rows]
    avg_percentage = round(
        sum(percentages) / len(percentages), 2
    ) if percentages else 0.0

    trend_end = date.fromisoformat(end_date) if end_date else utc_now().date()
    trend_start = (
        date.fromisoformat(start_date)
        if start_date
        else trend_end - timedelta(days=29)
    )
    trend_days = [
        trend_start + timedelta(days=offset)
        for offset in range(max(0, (trend_end - trend_start).days + 1))
    ]
    trend_counts = {
        day: {"registered": 0, "exam_assignments": 0}
        for day in trend_days
    }
    trend_start_at = datetime.combine(trend_start, datetime.min.time())
    trend_end_at = datetime.combine(trend_end + timedelta(days=1), datetime.min.time())

    registrations_query = db.query(StudentDriveRegistration.registered_at).filter(
        StudentDriveRegistration.registered_at >= trend_start_at,
        StudentDriveRegistration.registered_at < trend_end_at,
    )
    assignments_query = (
        db.query(StudentExaminationAssignment.assigned_at)
        .join(Examination, StudentExaminationAssignment.exam_id == Examination.id)
        .filter(
            StudentExaminationAssignment.assigned_at >= trend_start_at,
            StudentExaminationAssignment.assigned_at < trend_end_at,
        )
    )
    if drive_id:
        registrations_query = registrations_query.filter(
            StudentDriveRegistration.drive_id == drive_id
        )
        assignments_query = assignments_query.filter(Examination.drive_id == drive_id)

    for (registered_at,) in registrations_query.all():
        day = registered_at.date()
        if day in trend_counts:
            trend_counts[day]["registered"] += 1

    for (assigned_at,) in assignments_query.all():
        day = assigned_at.date()
        if day in trend_counts:
            trend_counts[day]["exam_assignments"] += 1

    recruitment_trend = [
        {
            "date": day.isoformat(),
            "registrations": counts["registered"],
            "exam_assignments": counts["exam_assignments"],
        }
        for day, counts in trend_counts.items()
    ]

    shortlisted = db.query(InterviewSchedule).count()
    selected = db.query(InterviewEvaluation).filter(InterviewEvaluation.decision == "SELECTED").count()

    # Chart 1: College-wise average percentage
    col_stats = {}
    for res, _, _, col, _, _ in eval_rows:
        col_stats.setdefault(col.code, []).append(_dashboard_percentage(res.percentage))
    college_performance = [
        {"college": code, "avg_percentage": round(sum(vals) / len(vals), 2)}
        for code, vals in col_stats.items()
    ]

    # Chart 2: Pass/Fail distribution
    pass_fail_distribution = [
        {"status": "PASS", "count": passed_students},
        {"status": "FAIL", "count": failed_students},
    ]

    # Chart 3: Drive-wise participation & avg marks
    drive_rows = db.query(CampusDrive).all()
    drive_participation = []
    for drv in drive_rows:
        stu_count = db.query(StudentDriveRegistration).filter(StudentDriveRegistration.drive_id == drv.id).count()
        marks = [float(r.obtained_marks) for r, _, _, _, _, d in eval_rows if d.id == drv.id]
        drive_participation.append(
            {
                "drive": drv.drive_code,
                "students": stu_count,
                "avg_marks": round(sum(marks) / len(marks), 2) if marks else 0,
            }
        )

    # Chart 4: Interview decisions
    dec_counts = (
        db.query(InterviewEvaluation.decision, func.count(InterviewEvaluation.id))
        .filter(InterviewEvaluation.decision != "PENDING")
        .group_by(InterviewEvaluation.decision)
        .all()
    )
    interview_selection = [{"decision": dec, "count": cnt} for dec, cnt in dec_counts]

    return {
        "kpis": {
            "total_students": total_students,
            "total_colleges": total_colleges,
            "active_drives": active_drives,
            "total_examinations": total_exams,
            "ongoing_examinations": ongoing_exams,
            "submitted_examinations": submitted_exams,
            "pending_examinations": pending_exams,
            "passed_students": passed_students,
            "failed_students": failed_students,
            "shortlisted_for_interview": shortlisted,
            "selected_candidates": selected,
            "average_percentage": avg_percentage,
        },
        "charts": {
            "recruitment_trend": recruitment_trend,
            "college_performance": college_performance,
            "pass_fail_distribution": pass_fail_distribution,
            "drive_participation": drive_participation,
            "interview_selection": interview_selection,
        },
    }


@router.get("/employees")
def list_employees(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN")),
):
    rows = (
        db.query(User, Role)
        .join(Role, User.role_id == Role.id)
        .filter(Role.name.in_(["SUPER_ADMIN", "HR_ADMIN", "EXAMINER", "INTERVIEWER"]))
        .order_by(User.created_at.desc())
        .all()
    )
    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "employee_code": u.employee_code,
            "department": u.department,
            "role": r.name,
            "account_status": u.account_status,
            "is_active": u.is_active,
        }
        for u, r in rows
    ]


@router.post("/employees", status_code=201)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN")),
):
    actor_role = actor.role.name if actor.role else None
    if actor_role != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Only Super Admin can create Admin or Staff accounts")
    if db.query(User).filter(User.email == payload.email.lower().strip()).first():
        raise HTTPException(status_code=400, detail="Email already exists")
    ensure_rbac_configuration(db)
    role = db.query(Role).filter(Role.name == payload.role).first()
    if not role or role.name == "STUDENT":
        raise HTTPException(status_code=400, detail="Invalid admin/staff role")

    is_active = payload.account_status == "ACTIVE"
    user = User(
        role_id=role.id,
        full_name=payload.full_name,
        email=payload.email.lower().strip(),
        mobile=payload.mobile,
        password_hash=hash_password(payload.password),
        employee_code=payload.employee_code,
        department=payload.department,
        account_status=payload.account_status,
        created_by=actor.id,
        is_active=is_active,
    )
    db.add(user)
    db.flush()

    if role.name == "INTERVIEWER":
        db.add(
            Interviewer(
                user_id=user.id,
                designation=payload.designation or "Interviewer",
                expertise_areas=payload.expertise_areas,
            )
        )
    if role.name == "EXAMINER":
        for exam_id in payload.assigned_exam_ids:
            db.add(
                ExamExaminerAssignment(
                    exam_id=exam_id,
                    user_id=user.id,
                    assigned_by=actor.id,
                )
            )

    record_audit_log(db, user_id=actor.id, action="CREATE_EMPLOYEE", entity_type="User", entity_id=str(user.id))
    db.commit()
    return {"id": user.id, "role": role.name, "account_status": user.account_status}


@router.put("/employees/{user_id}")
def toggle_employee(
    user_id: int,
    payload: EmployeeToggle,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Employee not found")
    user.is_active = payload.is_active
    user.account_status = "ACTIVE" if payload.is_active else "INACTIVE"
    if not payload.is_active:
        db.query(UserSession).filter(
            UserSession.user_id == user.id, UserSession.is_active == True
        ).update({"is_active": False, "revoked_at": utc_now()})
    record_audit_log(db, user_id=actor.id, action="TOGGLE_EMPLOYEE", entity_type="User", entity_id=str(user.id), new_values={"is_active": payload.is_active})
    db.commit()
    return {"message": "Employee updated"}


@router.get("/audit-logs")
def list_audit_logs(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = (
        db.query(AuditLog, User)
        .outerjoin(User, AuditLog.user_id == User.id)
        .order_by(AuditLog.created_at.desc())
        .limit(150)
        .all()
    )
    return [
        {
            "id": log.id,
            "actor_email": u.email if u else None,
            "action": log.action,
            "entity_type": log.entity_type,
            "entity_id": log.entity_id,
            "ip_address": log.ip_address,
            "created_at": log.created_at.isoformat(),
        }
        for log, u in rows
    ]
