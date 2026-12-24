from io import BytesIO
from typing import Optional
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session
from app.models.examination import (
    AttemptQuestion,
    ExamPaperAnswerKey,
    Examination,
    ExaminationResult,
    Question,
    QuestionOption,
    StudentAnswer,
    StudentExaminationAttempt,
    StudentPaperAnswer,
)
from app.models.interview import InterviewEvaluation, InterviewRound, InterviewSchedule, Interviewer
from app.models.recruitment import CampusDrive, College, Student
from app.models.security import ExaminationActivityLog
from app.models.auth import User

HEADER_FILL = PatternFill(start_color="0F5C3A", end_color="0F5C3A", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)


def _style_header(ws, headers: list[str]):
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[get_column_letter(col_idx)].width = max(16, len(headers[col_idx - 1]) + 4)
    ws.freeze_panes = "A2"


def build_recruitment_workbook(
    db: Session,
    *,
    college_id: Optional[str] = None,
    drive_id: Optional[str] = None,
    exam_id: Optional[str] = None,
    branch: Optional[str] = None,
    pass_fail_status: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[BytesIO, int]:
    """
    Generates the 6-sheet Excel report required in Phase 11:
      Sheet 1: All Student Results (25 columns)
      Sheet 2: Passed Students
      Sheet 3: Failed Students
      Sheet 4: Question-wise Answer Evaluation
      Sheet 5: Security Violation Reports
      Sheet 6: Interview Evaluation
    """
    wb = Workbook()

    result_headers = [
        "Serial Number",
        "Student Name",
        "Student ID",
        "College Name",
        "Branch",
        "Email",
        "Mobile Number",
        "Recruitment Drive",
        "Examination Name",
        "Total Questions",
        "Attempted Questions",
        "Correct Answers",
        "Incorrect Answers",
        "Unanswered Questions",
        "Total Marks",
        "Obtained Marks",
        "Negative Marks",
        "Percentage",
        "Passing Marks",
        "Pass/Fail Status",
        "Start Time",
        "Submission Time",
        "Time Taken (sec)",
        "Security Violations",
        "Proctoring Review Status",
    ]

    ws_all = wb.active
    ws_all.title = "All Student Results"
    _style_header(ws_all, result_headers)

    ws_pass = wb.create_sheet("Passed Students")
    _style_header(ws_pass, result_headers)

    ws_fail = wb.create_sheet("Failed Students")
    _style_header(ws_fail, result_headers)

    ws_qwise = wb.create_sheet("Question-wise Answer Evaluation")
    _style_header(
        ws_qwise,
        [
            "Student ID",
            "Student Name",
            "Examination",
            "Question #",
            "Question Text",
            "Selected Answer",
            "Correct Answer",
            "Status",
        ],
    )

    ws_sec = wb.create_sheet("Security Violation Reports")
    _style_header(
        ws_sec,
        [
            "Student ID",
            "Student Name",
            "Examination",
            "Event Type",
            "Severity",
            "Occurred At",
            "Details",
        ],
    )

    ws_int = wb.create_sheet("Interview Evaluation")
    _style_header(
        ws_int,
        [
            "Student ID",
            "Student Name",
            "Round Name",
            "Interview Type",
            "Interviewer",
            "Technical Score",
            "Communication Score",
            "Problem Solving Score",
            "Overall Score",
            "Decision",
            "Internal Remarks",
            "Submitted At",
        ],
    )

    rows_query = (
        db.query(ExaminationResult, StudentExaminationAttempt, Student, College, Examination, CampusDrive)
        .join(StudentExaminationAttempt, ExaminationResult.attempt_id == StudentExaminationAttempt.id)
        .join(Student, StudentExaminationAttempt.student_id == Student.id)
        .join(College, Student.college_id == College.id)
        .join(Examination, StudentExaminationAttempt.exam_id == Examination.id)
        .join(CampusDrive, Examination.drive_id == CampusDrive.id)
    )

    if college_id:
        rows_query = rows_query.filter(College.id == college_id)
    if drive_id:
        rows_query = rows_query.filter(CampusDrive.id == drive_id)
    if exam_id:
        rows_query = rows_query.filter(Examination.id == exam_id)
    if branch:
        rows_query = rows_query.filter(Student.branch.ilike(f"%{branch}%"))
    if pass_fail_status:
        rows_query = rows_query.filter(ExaminationResult.pass_fail_status == pass_fail_status)
    if start_date:
        rows_query = rows_query.filter(ExaminationResult.evaluated_at >= start_date)
    if end_date:
        rows_query = rows_query.filter(ExaminationResult.evaluated_at <= f"{end_date} 23:59:59")

    records = rows_query.order_by(ExaminationResult.evaluated_at.desc()).all()

    attempt_ids = []
    pass_idx = 1
    fail_idx = 1
    for serial, (res, att, stu, col, ex, drv) in enumerate(records, start=1):
        attempt_ids.append((att.id, stu, ex))
        row_values = [
            serial,
            stu.full_name,
            stu.student_code,
            col.name,
            stu.branch,
            stu.email,
            stu.mobile_number,
            drv.title,
            ex.title,
            res.total_questions,
            res.attempted_questions,
            res.correct_answers,
            res.incorrect_answers,
            res.unanswered_questions,
            float(res.total_marks),
            float(res.obtained_marks),
            float(res.negative_marks),
            float(res.percentage),
            float(res.passing_marks),
            res.pass_fail_status,
            att.started_at.isoformat() if att.started_at else "",
            att.submitted_at.isoformat() if att.submitted_at else "",
            res.time_taken_seconds,
            att.violation_count,
            res.proctoring_review_status,
        ]
        ws_all.append(row_values)
        if res.pass_fail_status == "PASS":
            ws_pass.append([pass_idx] + row_values[1:])
            pass_idx += 1
        else:
            ws_fail.append([fail_idx] + row_values[1:])
            fail_idx += 1

    # Sheet 4 & Sheet 5 scoped to matching attempts
    for att_id, stu, ex in attempt_ids:
        paper_keys = (
            db.query(ExamPaperAnswerKey)
            .filter(ExamPaperAnswerKey.exam_id == ex.id)
            .order_by(ExamPaperAnswerKey.question_number.asc())
            .all()
        )
        if ex.paper_file_path and paper_keys:
            p_ans_map = {
                a.question_number: a
                for a in db.query(StudentPaperAnswer).filter(StudentPaperAnswer.attempt_id == att_id).all()
            }
            for pk in paper_keys:
                ans = p_ans_map.get(pk.question_number)
                sel = ans.selected_option if ans else None
                opt_map = {"A": pk.option_a, "B": pk.option_b, "C": pk.option_c, "D": pk.option_d}
                sel_txt = f"{sel} ({opt_map[sel]})" if sel and opt_map.get(sel) else (sel or "—")
                corr_txt = (
                    f"{pk.correct_option} ({opt_map[pk.correct_option]})"
                    if opt_map.get(pk.correct_option)
                    else pk.correct_option
                )
                status_label = "Unanswered" if not sel else ("Correct" if sel == pk.correct_option else "Incorrect")
                ws_qwise.append(
                    [
                        stu.student_code,
                        stu.full_name,
                        ex.title,
                        pk.question_number,
                        pk.question_text or f"Question {pk.question_number}",
                        sel_txt,
                        corr_txt,
                        status_label,
                    ]
                )
        else:
            aqs = (
                db.query(AttemptQuestion)
                .filter(AttemptQuestion.attempt_id == att_id)
                .order_by(AttemptQuestion.question_order.asc())
                .all()
            )
            ans_map = {
                a.attempt_question_id: a
                for a in db.query(StudentAnswer).filter(StudentAnswer.attempt_id == att_id).all()
            }
            for aq in aqs:
                q = db.query(Question).filter(Question.id == aq.question_id).first()
                if not q:
                    continue
                correct_opt = next((o for o in q.options if o.is_correct), None)
                ans = ans_map.get(aq.id)
                selected_opt = (
                    db.query(QuestionOption).filter(QuestionOption.id == ans.selected_option_id).first()
                    if ans and ans.selected_option_id
                    else None
                )
                status_label = (
                    "Unanswered"
                    if not selected_opt
                    else ("Correct" if selected_opt.is_correct else "Incorrect")
                )
                ws_qwise.append(
                    [
                        stu.student_code,
                        stu.full_name,
                        ex.title,
                        aq.question_order,
                        q.question_text,
                        selected_opt.option_text if selected_opt else "—",
                        correct_opt.option_text if correct_opt else "—",
                        status_label,
                    ]
                )

        logs = (
            db.query(ExaminationActivityLog)
            .filter(ExaminationActivityLog.attempt_id == att_id)
            .order_by(ExaminationActivityLog.occurred_at.asc())
            .all()
        )
        for log in logs:
            ws_sec.append(
                [
                    stu.student_code,
                    stu.full_name,
                    ex.title,
                    log.event_type,
                    log.severity,
                    log.occurred_at.isoformat(),
                    log.details_json or "",
                ]
            )

    # Sheet 6: Interview Evaluations
    eval_rows = (
        db.query(InterviewEvaluation, InterviewSchedule, InterviewRound, Student, Interviewer, User)
        .join(InterviewSchedule, InterviewEvaluation.schedule_id == InterviewSchedule.id)
        .join(InterviewRound, InterviewSchedule.round_id == InterviewRound.id)
        .join(Student, InterviewSchedule.student_id == Student.id)
        .join(Interviewer, InterviewEvaluation.interviewer_id == Interviewer.id)
        .join(User, Interviewer.user_id == User.id)
    )
    if drive_id:
        eval_rows = eval_rows.filter(InterviewRound.drive_id == drive_id)

    for ev, sched, rnd, stu, iv, iv_user in eval_rows.all():
        ws_int.append(
            [
                stu.student_code,
                stu.full_name,
                rnd.round_name,
                rnd.interview_type,
                iv_user.full_name,
                float(ev.technical_score),
                float(ev.communication_score),
                float(ev.problem_solving_score),
                float(ev.overall_score),
                ev.decision,
                ev.internal_remarks or "",
                ev.submitted_at.isoformat() if ev.submitted_at else "",
            ]
        )

    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream, len(records)
