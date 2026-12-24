from decimal import Decimal
import json
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.database.session import get_db, utc_now
from app.models.audit import ReportExport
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
    StudentExaminationAttempt,
    StudentPaperAnswer,
)
from app.models.recruitment import CampusDrive, College, Student
from app.reports.excel_exporter import build_recruitment_workbook
from app.schemas.common import ManualReviewRequest
from app.security.dependencies import get_assigned_exam_ids, require_roles
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/admin/results", tags=["HR Results & Excel Reports"])


@router.get("")
def list_results(
    search: Optional[str] = None,
    pass_fail_status: Optional[str] = None,
    exam_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    q = (
        db.query(ExaminationResult, StudentExaminationAttempt, Student, College, Examination)
        .join(StudentExaminationAttempt, ExaminationResult.attempt_id == StudentExaminationAttempt.id)
        .join(Student, StudentExaminationAttempt.student_id == Student.id)
        .join(College, Student.college_id == College.id)
        .join(Examination, StudentExaminationAttempt.exam_id == Examination.id)
    )
    if current_user.role and current_user.role.name == "EXAMINER":
        assigned_ids = get_assigned_exam_ids(db, current_user)
        if not assigned_ids:
            return []
        q = q.filter(Examination.id.in_(assigned_ids))
    if pass_fail_status:
        q = q.filter(ExaminationResult.pass_fail_status == pass_fail_status)
    if exam_id:
        q = q.filter(Examination.id == exam_id)
    if search:
        like = f"%{search}%"
        q = q.filter(
            (Student.full_name.ilike(like))
            | (Student.student_code.ilike(like))
            | (Examination.title.ilike(like))
        )

    rows = q.order_by(ExaminationResult.evaluated_at.desc()).all()
    return [
        {
            "result_id": res.id,
            "attempt_id": att.id,
            "student_name": stu.full_name,
            "student_code": stu.student_code,
            "college_name": col.name,
            "branch": stu.branch,
            "exam_title": ex.title,
            "total_questions": res.total_questions,
            "attempted_questions": res.attempted_questions,
            "correct_answers": res.correct_answers,
            "incorrect_answers": res.incorrect_answers,
            "unanswered_questions": res.unanswered_questions,
            "total_marks": float(res.total_marks),
            "obtained_marks": float(res.obtained_marks),
            "negative_marks": float(res.negative_marks),
            "percentage": float(res.percentage),
            "passing_marks": float(res.passing_marks),
            "pass_fail_status": res.pass_fail_status,
            "violation_count": att.violation_count,
            "proctoring_review_status": res.proctoring_review_status,
            "hr_remarks": res.hr_remarks,
            "is_manually_overridden": res.is_manually_overridden,
        }
        for res, att, stu, col, ex in rows
    ]


@router.get("/export-excel")
def export_excel_report(
    college_id: Optional[str] = None,
    drive_id: Optional[str] = None,
    exam_id: Optional[str] = None,
    branch: Optional[str] = None,
    pass_fail_status: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    stream, row_count = build_recruitment_workbook(
        db,
        college_id=college_id,
        drive_id=drive_id,
        exam_id=exam_id,
        branch=branch,
        pass_fail_status=pass_fail_status,
        start_date=start_date,
        end_date=end_date,
    )
    filename = f"Diaspark_Hiring_Report_{utc_now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    db.add(
        ReportExport(
            exported_by=actor.id,
            drive_id=int(drive_id) if drive_id else None,
            exam_id=int(exam_id) if exam_id else None,
            report_type="RECRUITMENT_WORKBOOK_6_SHEET",
            filters_json=json.dumps(
                {
                    "college_id": college_id,
                    "drive_id": drive_id,
                    "exam_id": exam_id,
                    "branch": branch,
                    "pass_fail_status": pass_fail_status,
                }
            ),
            file_name=filename,
            row_count=row_count,
        )
    )
    record_audit_log(db, user_id=actor.id, action="EXPORT_EXCEL", entity_type="ReportExport", new_values={"file": filename, "rows": row_count})
    db.commit()

    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/exports/history")
def export_history(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = db.query(ReportExport).order_by(ReportExport.created_at.desc()).limit(50).all()
    return [
        {
            "id": r.id,
            "file_name": r.file_name,
            "row_count": r.row_count,
            "report_type": r.report_type,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/{attempt_id}")
def get_result_detail(
    attempt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    res = db.query(ExaminationResult).filter(ExaminationResult.attempt_id == attempt_id).first()
    if not res:
        raise HTTPException(status_code=404, detail="Result not found")
    att = db.query(StudentExaminationAttempt).filter(StudentExaminationAttempt.id == attempt_id).first()
    if (
        current_user.role
        and current_user.role.name == "EXAMINER"
        and (not att or att.exam_id not in get_assigned_exam_ids(db, current_user))
    ):
        raise HTTPException(status_code=403, detail="Result is outside your assigned examinations")
    return {
        "result_id": res.id,
        "attempt_id": res.attempt_id,
        "obtained_marks": float(res.obtained_marks),
        "total_marks": float(res.total_marks),
        "percentage": float(res.percentage),
        "pass_fail_status": res.pass_fail_status,
        "hr_remarks": res.hr_remarks,
        "is_manually_overridden": res.is_manually_overridden,
        "override_reason": res.override_reason,
    }


@router.get("/{attempt_id}/answers")
def get_question_wise_answers(
    attempt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    res = db.query(ExaminationResult).filter(ExaminationResult.attempt_id == attempt_id).first()
    att = db.query(StudentExaminationAttempt).filter(StudentExaminationAttempt.id == attempt_id).first()
    if not res or not att:
        raise HTTPException(status_code=404, detail="Attempt result not found")
    if (
        current_user.role
        and current_user.role.name == "EXAMINER"
        and att.exam_id not in get_assigned_exam_ids(db, current_user)
    ):
        raise HTTPException(status_code=403, detail="Result is outside your assigned examinations")
    stu = db.query(Student).filter(Student.id == att.student_id).first()
    ex = db.query(Examination).filter(Examination.id == att.exam_id).first()

    paper_keys = (
        db.query(ExamPaperAnswerKey)
        .filter(ExamPaperAnswerKey.exam_id == att.exam_id)
        .order_by(ExamPaperAnswerKey.question_number.asc())
        .all()
    )
    if ex and ex.paper_file_path and len(paper_keys) == ex.total_questions:
        paper_answers = {
            answer.question_number: answer
            for answer in db.query(StudentPaperAnswer)
            .filter(StudentPaperAnswer.attempt_id == att.id)
            .all()
        }
        q_list = []
        for answer_key in paper_keys:
            answer = paper_answers.get(answer_key.question_number)
            selected_option = answer.selected_option if answer else None
            is_unanswered = selected_option is None
            is_correct = selected_option == answer_key.correct_option
            marks_awarded = (
                0.0
                if is_unanswered
                else float(answer_key.marks)
                if is_correct
                else -float(answer_key.negative_marks)
            )
            option_map = {
                "A": answer_key.option_a,
                "B": answer_key.option_b,
                "C": answer_key.option_c,
                "D": answer_key.option_d,
            }
            selected_label = (
                f"{selected_option} ({option_map[selected_option]})"
                if selected_option and option_map.get(selected_option)
                else selected_option
            )
            correct_label = (
                f"{answer_key.correct_option} ({option_map[answer_key.correct_option]})"
                if option_map.get(answer_key.correct_option)
                else answer_key.correct_option
            )
            q_list.append(
                {
                    "attempt_question_id": answer_key.question_number,
                    "category_name": "Uploaded paper",
                    "question_text": (
                        answer_key.question_text
                        or f"Question {answer_key.question_number} from the uploaded paper"
                    ),
                    "selected_option_text": selected_label,
                    "correct_option_text": correct_label,
                    "is_unanswered": is_unanswered,
                    "is_correct": is_correct,
                    "marks_awarded": marks_awarded,
                }
            )
        return {
            "attempt_id": att.id,
            "student_name": stu.full_name if stu else "",
            "exam_title": ex.title,
            "correct_answers": res.correct_answers,
            "incorrect_answers": res.incorrect_answers,
            "unanswered_questions": res.unanswered_questions,
            "negative_marks": float(res.negative_marks),
            "time_taken_seconds": res.time_taken_seconds,
            "questions": q_list,
        }

    aqs = (
        db.query(AttemptQuestion)
        .filter(AttemptQuestion.attempt_id == att.id)
        .order_by(AttemptQuestion.question_order.asc())
        .all()
    )
    ans_map = {
        a.attempt_question_id: a
        for a in db.query(StudentAnswer).filter(StudentAnswer.attempt_id == att.id).all()
    }

    q_list = []
    for aq in aqs:
        q = db.query(Question).filter(Question.id == aq.question_id).first()
        cat = db.query(ExaminationCategory).filter(ExaminationCategory.id == q.category_id).first()
        correct_opt = next((o for o in q.options if o.is_correct), None)
        ans = ans_map.get(aq.id)
        selected_opt = (
            db.query(QuestionOption).filter(QuestionOption.id == ans.selected_option_id).first()
            if ans and ans.selected_option_id
            else None
        )
        is_unanswered = selected_opt is None
        is_correct = bool(selected_opt and selected_opt.is_correct)
        marks_awarded = 0.0 if is_unanswered else (float(q.marks) if is_correct else -float(q.negative_marks))
        q_list.append(
            {
                "attempt_question_id": aq.id,
                "category_name": cat.name if cat else "",
                "question_text": q.question_text,
                "selected_option_text": selected_opt.option_text if selected_opt else None,
                "correct_option_text": correct_opt.option_text if correct_opt else "",
                "is_unanswered": is_unanswered,
                "is_correct": is_correct,
                "marks_awarded": marks_awarded,
            }
        )

    return {
        "attempt_id": att.id,
        "student_name": stu.full_name if stu else "",
        "exam_title": ex.title if ex else "",
        "correct_answers": res.correct_answers,
        "incorrect_answers": res.incorrect_answers,
        "unanswered_questions": res.unanswered_questions,
        "negative_marks": float(res.negative_marks),
        "time_taken_seconds": res.time_taken_seconds,
        "questions": q_list,
    }


@router.put("/{attempt_id}/manual-review")
def manual_review_override(
    attempt_id: int,
    payload: ManualReviewRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    res = db.query(ExaminationResult).filter(ExaminationResult.attempt_id == attempt_id).first()
    if not res:
        raise HTTPException(status_code=404, detail="Result not found")

    old_snapshot = {
        "obtained_marks": float(res.obtained_marks),
        "pass_fail_status": res.pass_fail_status,
        "proctoring_review_status": res.proctoring_review_status,
    }

    res.obtained_marks = payload.obtained_marks
    if res.total_marks > 0:
        res.percentage = ((Decimal(payload.obtained_marks) / Decimal(res.total_marks)) * Decimal("100")).quantize(
            Decimal("0.01")
        )
    res.pass_fail_status = "PASS" if Decimal(payload.obtained_marks) >= Decimal(res.passing_marks) else "FAIL"
    res.hr_remarks = payload.hr_remarks
    res.proctoring_review_status = payload.proctoring_review_status
    res.is_manually_overridden = True
    res.override_reason = payload.override_reason
    res.overridden_by = actor.id
    res.overridden_at = utc_now()

    record_audit_log(
        db,
        user_id=actor.id,
        action="MANUAL_RESULT_OVERRIDE",
        entity_type="ExaminationResult",
        entity_id=str(res.id),
        old_values=old_snapshot,
        new_values={
            "obtained_marks": float(res.obtained_marks),
            "pass_fail_status": res.pass_fail_status,
            "reason": payload.override_reason,
        },
    )
    db.commit()
    return {"message": "Manual evaluation saved and audited"}
