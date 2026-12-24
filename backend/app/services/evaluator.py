from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy.orm import Session
from app.database.session import utc_now
from app.models.examination import (
    AttemptQuestion,
    ExamPaperAnswerKey,
    Examination,
    ExaminationResult,
    Question,
    QuestionOption,
    StudentAnswer,
    StudentExaminationAssignment,
    StudentExaminationAttempt,
    StudentPaperAnswer,
)
from app.models.security import ExamAttemptSession


def evaluate_and_finalize_attempt(
    db: Session,
    attempt: StudentExaminationAttempt,
    submission_type: str = "MANUAL",
) -> ExaminationResult:
    """
    Locks the attempt and computes objective evaluation strictly on the backend.
    Idempotent if result already exists.
    """
    existing = (
        db.query(ExaminationResult)
        .filter(ExaminationResult.attempt_id == attempt.id)
        .first()
    )
    if existing:
        return existing

    now = utc_now()
    if not attempt.submitted_at:
        attempt.submitted_at = now
    attempt.is_locked = True
    attempt.submission_type = submission_type
    attempt.status = {
        "MANUAL": "SUBMITTED",
        "TIMER_EXPIRED": "EXPIRED",
        "SECURITY_REVIEW": "UNDER_REVIEW",
        "SECURITY_DISQUALIFICATION": "DISQUALIFIED",
    }.get(submission_type, "AUTO_SUBMITTED")

    exam_session = (
        db.query(ExamAttemptSession)
        .filter(ExamAttemptSession.attempt_id == attempt.id, ExamAttemptSession.is_active == True)
        .first()
    )
    if exam_session:
        exam_session.is_active = False
        exam_session.revoked_at = now

    assignment = (
        db.query(StudentExaminationAssignment)
        .filter(StudentExaminationAssignment.id == attempt.assignment_id)
        .first()
    )
    if assignment:
        assignment.status = attempt.status

    exam = db.query(Examination).filter(Examination.id == attempt.exam_id).first()
    paper_answer_keys = (
        db.query(ExamPaperAnswerKey)
        .filter(ExamPaperAnswerKey.exam_id == attempt.exam_id)
        .order_by(ExamPaperAnswerKey.question_number.asc())
        .all()
    )
    total_questions = 0
    attempted_questions = 0
    correct_answers = 0
    incorrect_answers = 0
    unanswered_questions = 0
    total_marks = Decimal("0.00")
    positive_marks = Decimal("0.00")
    negative_marks = Decimal("0.00")

    if paper_answer_keys and exam and exam.paper_file_path:
        paper_answers = {
            answer.question_number: answer
            for answer in db.query(StudentPaperAnswer)
            .filter(StudentPaperAnswer.attempt_id == attempt.id)
            .all()
        }
        total_questions = len(paper_answer_keys)
        for key in paper_answer_keys:
            marks = Decimal(key.marks)
            total_marks += marks
            answer = paper_answers.get(key.question_number)
            if not answer or not answer.selected_option:
                unanswered_questions += 1
            elif answer.selected_option == key.correct_option:
                attempted_questions += 1
                correct_answers += 1
                positive_marks += marks
            else:
                attempted_questions += 1
                incorrect_answers += 1
                negative_marks += Decimal(key.negative_marks)
    else:
        attempt_questions = (
            db.query(AttemptQuestion)
            .filter(AttemptQuestion.attempt_id == attempt.id)
            .order_by(AttemptQuestion.question_order.asc())
            .all()
        )
        answers = (
            db.query(StudentAnswer)
            .filter(StudentAnswer.attempt_id == attempt.id)
            .all()
        )
        answer_by_aq = {a.attempt_question_id: a for a in answers}

        total_questions = len(attempt_questions)
        for aq in attempt_questions:
            q = db.query(Question).filter(Question.id == aq.question_id).first()
            if not q:
                continue
            total_marks += Decimal(q.marks)
            ans = answer_by_aq.get(aq.id)
            if not ans or not ans.selected_option_id:
                unanswered_questions += 1
                continue

            attempted_questions += 1
            opt = (
                db.query(QuestionOption)
                .filter(
                    QuestionOption.id == ans.selected_option_id,
                    QuestionOption.question_id == q.id,
                )
                .first()
            )
            if opt and opt.is_correct:
                correct_answers += 1
                positive_marks += Decimal(q.marks)
            else:
                incorrect_answers += 1
                negative_marks += Decimal(q.negative_marks)

    obtained_marks = (positive_marks - negative_marks).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    if total_marks > 0:
        percentage = ((obtained_marks / total_marks) * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        percentage = Decimal("0.00")

    passing_marks = Decimal(exam.passing_marks) if exam else Decimal("0.00")
    pass_fail = "PASS" if obtained_marks >= passing_marks else "FAIL"

    time_taken = max(0, int((attempt.submitted_at - attempt.started_at).total_seconds()))

    result = ExaminationResult(
        attempt_id=attempt.id,
        total_questions=total_questions,
        attempted_questions=attempted_questions,
        correct_answers=correct_answers,
        incorrect_answers=incorrect_answers,
        unanswered_questions=unanswered_questions,
        total_marks=total_marks,
        obtained_marks=obtained_marks,
        negative_marks=negative_marks.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        percentage=percentage,
        passing_marks=passing_marks,
        pass_fail_status=pass_fail,
        time_taken_seconds=time_taken,
        proctoring_review_status="FLAGGED" if attempt.violation_count > 0 else "CLEAR",
    )
    db.add(result)
    db.flush()
    return result
