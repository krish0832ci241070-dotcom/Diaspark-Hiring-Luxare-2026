from decimal import Decimal
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db, utc_now
from app.models.auth import User
from app.models.interview import (
    InterviewEvaluation,
    InterviewFeedback,
    InterviewRound,
    InterviewSchedule,
    Interviewer,
)
from app.models.recruitment import CampusDrive, College, Student
from app.schemas.common import (
    AssignInterviewerRequest,
    EvaluationCreate,
    InterviewAssignStudentsRequest,
    InterviewRoundCreate,
)
from app.security.dependencies import require_roles
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["Interviews"])


@router.get("/api/interviews")
def list_interview_rounds(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = (
        db.query(InterviewRound, CampusDrive)
        .join(CampusDrive, InterviewRound.drive_id == CampusDrive.id)
        .order_by(InterviewRound.round_order.asc())
        .all()
    )
    return [
        {
            "id": r.id,
            "drive_id": r.drive_id,
            "drive_title": d.title,
            "round_name": r.round_name,
            "round_order": r.round_order,
            "interview_type": r.interview_type,
            "description": r.description,
            "is_active": r.is_active,
        }
        for r, d in rows
    ]


@router.post("/api/interviews", status_code=201)
def create_interview_round(
    payload: InterviewRoundCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rnd = InterviewRound(**payload.model_dump())
    db.add(rnd)
    db.flush()
    record_audit_log(db, user_id=actor.id, action="CREATE_INTERVIEW_ROUND", entity_type="InterviewRound", entity_id=str(rnd.id))
    db.commit()
    return {"id": rnd.id}


@router.get("/api/interviews/interviewers")
def list_interviewers(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = db.query(Interviewer, User).join(User, Interviewer.user_id == User.id).all()
    return [
        {
            "id": iv.id,
            "user_id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "designation": iv.designation,
            "expertise_areas": iv.expertise_areas,
        }
        for iv, u in rows
    ]


@router.post("/api/interviews/{round_id}/assign-students")
def assign_students_to_interview(
    round_id: int,
    payload: InterviewAssignStudentsRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rnd = db.query(InterviewRound).filter(InterviewRound.id == round_id).first()
    if not rnd:
        raise HTTPException(status_code=404, detail="Interview round not found")

    schedule_ids = []
    for sid in payload.student_ids:
        existing = (
            db.query(InterviewSchedule)
            .filter(
                InterviewSchedule.round_id == round_id,
                InterviewSchedule.student_id == sid,
            )
            .first()
        )
        if existing:
            existing.scheduled_start = payload.scheduled_start
            existing.scheduled_end = payload.scheduled_end
            existing.mode = payload.mode
            existing.meeting_link_or_room = payload.meeting_link_or_room
            existing.student_instructions = payload.student_instructions
            existing.is_published_to_student = payload.is_published_to_student
            schedule_ids.append(existing.id)
        else:
            sched = InterviewSchedule(
                round_id=round_id,
                student_id=sid,
                scheduled_start=payload.scheduled_start,
                scheduled_end=payload.scheduled_end,
                mode=payload.mode,
                meeting_link_or_room=payload.meeting_link_or_room,
                student_instructions=payload.student_instructions,
                is_published_to_student=payload.is_published_to_student,
                created_by=actor.id,
            )
            db.add(sched)
            db.flush()
            schedule_ids.append(sched.id)
    record_audit_log(db, user_id=actor.id, action="SCHEDULE_INTERVIEWS", entity_type="InterviewRound", entity_id=str(round_id))
    db.commit()
    return {"schedule_ids": schedule_ids}


@router.post("/api/interviews/{schedule_id}/assign-interviewer")
def assign_interviewer_to_schedule(
    schedule_id: int,
    payload: AssignInterviewerRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    sched = db.query(InterviewSchedule).filter(InterviewSchedule.id == schedule_id).first()
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found")
    existing = (
        db.query(InterviewEvaluation)
        .filter(
            InterviewEvaluation.schedule_id == schedule_id,
            InterviewEvaluation.interviewer_id == payload.interviewer_id,
        )
        .first()
    )
    if not existing:
        db.add(
            InterviewEvaluation(
                schedule_id=schedule_id,
                interviewer_id=payload.interviewer_id,
                technical_score=Decimal("0"),
                communication_score=Decimal("0"),
                problem_solving_score=Decimal("0"),
                overall_score=Decimal("0"),
                decision="PENDING",
            )
        )
        record_audit_log(db, user_id=actor.id, action="ASSIGN_INTERVIEWER", entity_type="InterviewSchedule", entity_id=str(schedule_id))
        db.commit()
    return {"assigned": True}


@router.get("/api/interviews/assigned/me")
def interviewer_assigned_candidates(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("INTERVIEWER")),
):
    iv = db.query(Interviewer).filter(Interviewer.user_id == current_user.id).first()
    if not iv:
        return []
    rows = (
        db.query(InterviewEvaluation, InterviewSchedule, InterviewRound, Student, College)
        .join(InterviewSchedule, InterviewEvaluation.schedule_id == InterviewSchedule.id)
        .join(InterviewRound, InterviewSchedule.round_id == InterviewRound.id)
        .join(Student, InterviewSchedule.student_id == Student.id)
        .join(College, Student.college_id == College.id)
        .filter(InterviewEvaluation.interviewer_id == iv.id)
        .order_by(InterviewSchedule.scheduled_start.asc())
        .all()
    )
    return [
        {
            "schedule_id": sched.id,
            "round_name": rnd.round_name,
            "interview_type": rnd.interview_type,
            "scheduled_start": sched.scheduled_start.isoformat(),
            "scheduled_end": sched.scheduled_end.isoformat(),
            "mode": sched.mode,
            "meeting_link_or_room": sched.meeting_link_or_room,
            "student_name": stu.full_name,
            "student_code": stu.student_code,
            "student_email": stu.email,
            "college_name": col.name,
            "branch": stu.branch,
            "graduation_year": stu.graduation_year,
            "cgpa": float(stu.cgpa) if stu.cgpa is not None else None,
            "resume_url": stu.resume_url,
            "already_evaluated": ev.decision != "PENDING",
        }
        for ev, sched, rnd, stu, col in rows
    ]


@router.get("/api/interviews/submitted/me")
def interviewer_submitted_feedback(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("INTERVIEWER")),
):
    iv = db.query(Interviewer).filter(Interviewer.user_id == current_user.id).first()
    if not iv:
        return []
    rows = (
        db.query(InterviewEvaluation, InterviewSchedule, InterviewRound, Student)
        .join(InterviewSchedule, InterviewEvaluation.schedule_id == InterviewSchedule.id)
        .join(InterviewRound, InterviewSchedule.round_id == InterviewRound.id)
        .join(Student, InterviewSchedule.student_id == Student.id)
        .filter(
            InterviewEvaluation.interviewer_id == iv.id,
            InterviewEvaluation.decision != "PENDING",
        )
        .order_by(InterviewEvaluation.submitted_at.desc())
        .all()
    )
    return [
        {
            "evaluation_id": ev.id,
            "student_name": stu.full_name,
            "student_code": stu.student_code,
            "round_name": rnd.round_name,
            "overall_score": float(ev.overall_score),
            "decision": ev.decision,
            "internal_remarks": ev.internal_remarks,
            "submitted_at": ev.submitted_at.isoformat(),
        }
        for ev, sched, rnd, stu in rows
    ]


@router.post("/api/interviews/{schedule_id}/evaluation")
def submit_interview_evaluation(
    schedule_id: int,
    payload: EvaluationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("INTERVIEWER", "HR_ADMIN", "SUPER_ADMIN")),
):
    iv = db.query(Interviewer).filter(Interviewer.user_id == current_user.id).first()
    if not iv:
        raise HTTPException(status_code=403, detail="Interviewer profile not found")

    ev = (
        db.query(InterviewEvaluation)
        .filter(
            InterviewEvaluation.schedule_id == schedule_id,
            InterviewEvaluation.interviewer_id == iv.id,
        )
        .first()
    )
    if not ev:
        raise HTTPException(status_code=403, detail="You are not assigned to this candidate schedule")

    ev.technical_score = payload.technical_score
    ev.communication_score = payload.communication_score
    ev.problem_solving_score = payload.problem_solving_score
    ev.overall_score = payload.overall_score
    ev.decision = payload.decision
    ev.internal_remarks = payload.internal_remarks
    ev.submitted_at = utc_now()

    sched = db.query(InterviewSchedule).filter(InterviewSchedule.id == schedule_id).first()
    if sched:
        sched.status = "COMPLETED"

    db.query(InterviewFeedback).filter(InterviewFeedback.evaluation_id == ev.id).delete()
    for item in payload.feedback_items:
        db.add(
            InterviewFeedback(
                evaluation_id=ev.id,
                topic_or_question=item.topic_or_question,
                score=item.score,
                remarks=item.remarks,
            )
        )

    record_audit_log(db, user_id=current_user.id, action="SUBMIT_INTERVIEW_EVAL", entity_type="InterviewEvaluation", entity_id=str(ev.id))
    db.commit()
    return {"message": "Evaluation submitted"}


@router.get("/api/admin/interviews/results")
def admin_interview_results(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = (
        db.query(InterviewEvaluation, InterviewSchedule, InterviewRound, Student, Interviewer, User)
        .join(InterviewSchedule, InterviewEvaluation.schedule_id == InterviewSchedule.id)
        .join(InterviewRound, InterviewSchedule.round_id == InterviewRound.id)
        .join(Student, InterviewSchedule.student_id == Student.id)
        .join(Interviewer, InterviewEvaluation.interviewer_id == Interviewer.id)
        .join(User, Interviewer.user_id == User.id)
        .filter(InterviewEvaluation.decision != "PENDING")
        .order_by(InterviewEvaluation.submitted_at.desc())
        .all()
    )
    return [
        {
            "evaluation_id": ev.id,
            "student_name": stu.full_name,
            "student_code": stu.student_code,
            "round_name": rnd.round_name,
            "interviewer_name": u.full_name,
            "technical_score": float(ev.technical_score),
            "communication_score": float(ev.communication_score),
            "problem_solving_score": float(ev.problem_solving_score),
            "overall_score": float(ev.overall_score),
            "decision": ev.decision,
            "submitted_at": ev.submitted_at.isoformat(),
        }
        for ev, sched, rnd, stu, iv, u in rows
    ]
