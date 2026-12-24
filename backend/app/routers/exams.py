from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO
import re
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
import pandas as pd
from sqlalchemy import func, true
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.auth import Role, User
from app.models.examination import (
    ExamExaminerAssignment,
    ExamPaperVersion,
    ExamPaperAnswerKey,
    Examination,
    ExaminationCategory,
    ExaminationQuestionRule,
    StudentExaminationAssignment,
    StudentExaminationAttempt,
)
from app.models.security import ExaminationSecuritySettings
from app.schemas.common import AssignExaminersRequest, AssignStudentsRequest, ExamCreate, ExamUpdate
from app.security.dependencies import get_assigned_exam_ids, require_roles
from app.services.audit_service import record_audit_log
from app.services.exam_schedule import exam_schedule_now
from app.services import exam_papers
from app.services.excel_paper_parser import parse_excel_paper_workbook, split_total_marks

router = APIRouter(prefix="/api/exams", tags=["Examinations"])


def _normalize_answer_key_header(value: object) -> str:
    header = re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")
    return {
        "question": "question_number",
        "question_no": "question_number",
        "q_no": "question_number",
        "correct_answer": "correct_option",
        "answer_key": "correct_option",
    }.get(header, header)


def _answer_key_cell(row: pd.Series, column: str) -> str:
    if column not in row.index:
        return ""
    value = row[column]
    return "" if pd.isna(value) else str(value).strip()


def _split_total_marks(total_marks: Decimal, question_count: int) -> list[Decimal]:
    total_cents = int((total_marks * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    base_cents, extra_cents = divmod(total_cents, question_count)
    return [
        Decimal(base_cents + (1 if index < extra_cents else 0)) / 100
        for index in range(question_count)
    ]


@router.get("")
def list_exams(
    include_archived: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    role_name = current_user.role.name if current_user.role else None
    q = db.query(Examination)
    if role_name == "EXAMINER" or not include_archived:
        q = q.filter(Examination.status != "ARCHIVED")
    if role_name == "EXAMINER":
        assigned_ids = get_assigned_exam_ids(db, current_user)
        if not assigned_ids:
            return []
        q = q.filter(Examination.id.in_(assigned_ids))
    exams = q.order_by(Examination.created_at.desc()).all()
    result = []
    for exam in exams:
        answer_key_count = (
            db.query(func.count(ExamPaperAnswerKey.id))
            .filter(ExamPaperAnswerKey.exam_id == exam.id)
            .scalar()
        )
        result.append({
            "id": exam.id,
            "drive_id": exam.drive_id,
            "title": exam.title,
            "exam_code": exam.exam_code,
            "description": exam.description,
            "instructions": exam.instructions,
            "duration_minutes": exam.duration_minutes,
            "total_questions": exam.total_questions,
            "total_marks": float(exam.total_marks),
            "passing_marks": float(exam.passing_marks),
            "start_window": exam.start_window.isoformat(),
            "end_window": exam.end_window.isoformat(),
            "question_rules": [
                {
                    "category_id": rule.category_id,
                    "difficulty": rule.difficulty,
                    "question_count": rule.question_count,
                }
                for rule in db.query(ExaminationQuestionRule)
                .filter(ExaminationQuestionRule.exam_id == exam.id)
                .all()
            ],
            "paper_file_name": exam.paper_file_name,
            "paper_version_count": (
                db.query(func.count(ExamPaperVersion.id))
                .filter(ExamPaperVersion.exam_id == exam.id)
                .scalar()
            ),
            "paper_answer_key_count": answer_key_count,
            "paper_exam_ready": bool(
                exam.paper_file_path
                and answer_key_count == exam.total_questions
            ),
            "status": exam.status,
            "is_published": exam.is_published,
        })
    return result


@router.post("", status_code=201)
def create_exam(
    payload: ExamCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    if db.query(Examination).filter(Examination.exam_code == payload.exam_code).first():
        raise HTTPException(status_code=400, detail="Exam code already exists")
    if payload.end_window <= payload.start_window:
        raise HTTPException(status_code=400, detail="end_window must be after start_window")

    exam = Examination(
        drive_id=payload.drive_id,
        title=payload.title,
        exam_code=payload.exam_code,
        description=payload.description,
        instructions=payload.instructions,
        duration_minutes=payload.duration_minutes,
        total_questions=payload.total_questions,
        total_marks=payload.total_marks,
        passing_marks=payload.passing_marks,
        start_window=payload.start_window,
        end_window=payload.end_window,
        created_by=actor.id,
    )
    db.add(exam)
    db.flush()

    for rule in payload.question_rules:
        db.add(
            ExaminationQuestionRule(
                exam_id=exam.id,
                category_id=rule.category_id,
                difficulty=rule.difficulty,
                question_count=rule.question_count,
            )
        )

    db.add(ExaminationSecuritySettings(exam_id=exam.id))
    record_audit_log(db, user_id=actor.id, action="CREATE_EXAM", entity_type="Examination", entity_id=str(exam.id))
    db.commit()
    return {"id": exam.id, "exam_code": exam.exam_code}


def _sync_excel_paper_to_db(
    db: Session,
    exam: Examination,
    parsed: dict,
    *,
    allow_resize_total_questions: bool = False,
) -> int:
    """Persists parsed questions + answer keys from an Excel workbook into ExamPaperAnswerKey."""
    questions = parsed.get("questions") or {}
    answer_keys = parsed.get("answer_keys") or {}

    if not answer_keys:
        if not allow_resize_total_questions or not questions:
            return 0
        q_nums = sorted(questions.keys())
        if not q_nums or q_nums != list(range(1, len(q_nums) + 1)):
            return 0
        exam.total_questions = len(q_nums)
        db.query(ExamPaperAnswerKey).filter(ExamPaperAnswerKey.exam_id == exam.id).delete(
            synchronize_session=False
        )
        return len(q_nums)

    q_nums = sorted(answer_keys.keys())
    expected_count = len(q_nums)
    if expected_count == 0 or q_nums != list(range(1, expected_count + 1)):
        return 0

    if allow_resize_total_questions and expected_count != exam.total_questions:
        exam.total_questions = expected_count

    if expected_count != exam.total_questions:
        return 0

    has_marks = [answer_keys[n].get("marks") is not None for n in q_nums]
    if all(has_marks):
        marks_list = [Decimal(answer_keys[n]["marks"]) for n in q_nums]
    else:
        marks_list = split_total_marks(Decimal(exam.total_marks), expected_count)

    db.query(ExamPaperAnswerKey).filter(ExamPaperAnswerKey.exam_id == exam.id).delete(
        synchronize_session=False
    )
    for idx, q_num in enumerate(q_nums):
        ak = answer_keys[q_num]
        qdata = questions.get(q_num, {})
        neg = ak.get("negative_marks")
        db.add(
            ExamPaperAnswerKey(
                exam_id=exam.id,
                question_number=q_num,
                question_text=qdata.get("question_text") or None,
                option_a=qdata.get("option_a") or None,
                option_b=qdata.get("option_b") or None,
                option_c=qdata.get("option_c") or None,
                option_d=qdata.get("option_d") or None,
                correct_option=ak["correct_option"],
                marks=marks_list[idx],
                negative_marks=Decimal(neg) if neg is not None and neg >= 0 else Decimal("0.00"),
            )
        )
    return expected_count


@router.post("/{exam_id}/paper", status_code=201)
async def upload_exam_paper(
    exam_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    exam = db.query(Examination).filter(Examination.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    existing_attempt = (
        db.query(StudentExaminationAttempt.id)
        .filter(StudentExaminationAttempt.exam_id == exam.id)
        .first()
    )
    if existing_attempt:
        raise HTTPException(status_code=409, detail="The examination paper cannot be uploaded or changed after an attempt has started")

    original_name = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    extension = Path(original_name).suffix.lower()
    if extension not in exam_papers.EXAM_PAPER_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX, XLSX, XLS, PNG, JPG, and JPEG examination papers are supported",
        )

    content = await file.read(exam_papers.MAX_EXAM_PAPER_SIZE + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded examination paper is empty")
    if len(content) > exam_papers.MAX_EXAM_PAPER_SIZE:
        raise HTTPException(status_code=413, detail="Examination paper must be 20 MB or smaller")
    _, signature = exam_papers.EXAM_PAPER_TYPES[extension]
    if not content.startswith(signature):
        raise HTTPException(status_code=400, detail=f"The uploaded file is not a valid {extension[1:].upper()} file")

    stored_name = f"{uuid.uuid4().hex}{extension}"
    stored_path = exam_papers.EXAM_PAPER_UPLOAD_DIR / stored_name
    imported_questions = 0
    try:
        exam_papers.EXAM_PAPER_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        stored_path.write_bytes(content)
        if exam.paper_file_path and exam.paper_file_name:
            existing_version = (
                db.query(ExamPaperVersion)
                .filter(
                    ExamPaperVersion.exam_id == exam.id,
                    ExamPaperVersion.stored_file_name == exam.paper_file_path,
                )
                .first()
            )
            if not existing_version:
                db.add(
                    ExamPaperVersion(
                        exam_id=exam.id,
                        file_name=exam.paper_file_name,
                        stored_file_name=exam.paper_file_path,
                        is_current=False,
                    )
                )
        db.query(ExamPaperVersion).filter(
            ExamPaperVersion.exam_id == exam.id,
            ExamPaperVersion.is_current == true(),
        ).update({"is_current": False}, synchronize_session=False)
        db.add(
            ExamPaperVersion(
                exam_id=exam.id,
                file_name=original_name[:255],
                stored_file_name=stored_name,
                is_current=True,
            )
        )
        exam.paper_file_name = original_name[:255]
        exam.paper_file_path = stored_name
        if extension in {".xlsx", ".xls"}:
            parsed = parse_excel_paper_workbook(content)
            imported_questions = _sync_excel_paper_to_db(
                db, exam, parsed, allow_resize_total_questions=True
            )
        record_audit_log(
            db,
            user_id=actor.id,
            action="UPLOAD_EXAM_PAPER",
            entity_type="Examination",
            entity_id=str(exam.id),
            new_values={"file_name": exam.paper_file_name, "imported_questions": imported_questions},
        )
        db.commit()
    except Exception:
        db.rollback()
        stored_path.unlink(missing_ok=True)
        raise

    return {
        "file_name": exam.paper_file_name,
        "imported_questions": imported_questions,
        "total_questions": exam.total_questions,
    }


@router.delete("/{exam_id}/paper")
def remove_exam_paper(
    exam_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    exam = db.query(Examination).filter(Examination.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    if not exam.paper_file_path or not exam.paper_file_name:
        raise HTTPException(status_code=404, detail="No examination paper is currently uploaded")
    if (
        db.query(StudentExaminationAttempt.id)
        .filter(StudentExaminationAttempt.exam_id == exam.id)
        .first()
    ):
        raise HTTPException(
            status_code=409,
            detail="The examination paper cannot be removed after an attempt has started",
        )

    existing_version = (
        db.query(ExamPaperVersion)
        .filter(
            ExamPaperVersion.exam_id == exam.id,
            ExamPaperVersion.stored_file_name == exam.paper_file_path,
        )
        .first()
    )
    if not existing_version:
        db.add(
            ExamPaperVersion(
                exam_id=exam.id,
                file_name=exam.paper_file_name,
                stored_file_name=exam.paper_file_path,
                is_current=False,
            )
        )
    db.query(ExamPaperVersion).filter(
        ExamPaperVersion.exam_id == exam.id,
        ExamPaperVersion.is_current == true(),
    ).update({"is_current": False}, synchronize_session=False)

    old_file_name = exam.paper_file_name
    exam.paper_file_name = None
    exam.paper_file_path = None
    record_audit_log(
        db,
        user_id=actor.id,
        action="REMOVE_EXAM_PAPER",
        entity_type="Examination",
        entity_id=str(exam.id),
        old_values={"file_name": old_file_name},
        new_values={"archived": True},
    )
    db.commit()
    return {"archived": True, "message": "Paper removed from the exam and retained in the archive"}


@router.post("/{exam_id}/paper-answer-key", status_code=201)
async def upload_paper_answer_key(
    exam_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    exam = db.query(Examination).filter(Examination.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    if Path(file.filename or "").suffix.lower() not in {".xlsx", ".xls"}:
        raise HTTPException(status_code=400, detail="Answer key must be an XLSX or XLS workbook")
    content = await file.read(exam_papers.MAX_EXAM_PAPER_SIZE + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The answer-key workbook is empty")
    if len(content) > exam_papers.MAX_EXAM_PAPER_SIZE:
        raise HTTPException(status_code=413, detail="Answer-key workbook must be 20 MB or smaller")

    existing_attempt = (
        db.query(StudentExaminationAttempt.id)
        .filter(StudentExaminationAttempt.exam_id == exam.id)
        .first()
    )
    if existing_attempt:
        raise HTTPException(status_code=409, detail="The answer key cannot be changed after an attempt has started")

    # First try flexible multi-sheet/offset Excel parser (supports S.NO | Correct Answer, Q.No | Answer, etc.)
    parsed = parse_excel_paper_workbook(content)
    parsed_keys = parsed.get("answer_keys") or {}
    parsed_questions = parsed.get("questions") or {}

    # Also merge question texts/options from already-uploaded Excel paper if present on disk
    if not parsed_questions and exam.paper_file_path and Path(exam.paper_file_path).suffix.lower() in {".xlsx", ".xls"}:
        paper_path = exam_papers.EXAM_PAPER_UPLOAD_DIR / Path(exam.paper_file_path).name
        if paper_path.is_file():
            paper_parsed = parse_excel_paper_workbook(paper_path.read_bytes())
            parsed_questions = paper_parsed.get("questions") or {}

    if parsed_keys and len(parsed_keys) == exam.total_questions and set(parsed_keys.keys()) == set(range(1, exam.total_questions + 1)):
        has_marks = [parsed_keys[n].get("marks") is not None for n in range(1, exam.total_questions + 1)]
        if any(has_marks) and not all(has_marks):
            raise HTTPException(
                status_code=400,
                detail="Either provide marks for every answer-key row or leave the marks column empty.",
            )
        if all(has_marks):
            total_sum = sum((Decimal(parsed_keys[n]["marks"]) for n in range(1, exam.total_questions + 1)), Decimal("0"))
            if total_sum <= 0:
                raise HTTPException(status_code=400, detail="Each marks value must be a positive number.")
            if total_sum != Decimal(exam.total_marks):
                raise HTTPException(
                    status_code=400,
                    detail=f"Answer-key marks must add up to the exam total of {exam.total_marks}.",
                )
        count = _sync_excel_paper_to_db(
            db,
            exam,
            {"questions": parsed_questions, "answer_keys": parsed_keys},
            allow_resize_total_questions=False,
        )
        record_audit_log(
            db,
            user_id=actor.id,
            action="UPLOAD_EXAM_PAPER_ANSWER_KEY",
            entity_type="Examination",
            entity_id=str(exam.id),
            new_values={"question_count": count},
        )
        db.commit()
        return {"created_count": count}

    try:
        df = pd.read_excel(BytesIO(content))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid answer-key workbook: {exc}")

    columns = [_normalize_answer_key_header(column) for column in df.columns]
    if len(set(columns)) != len(columns):
        raise HTTPException(status_code=400, detail="Answer-key workbook has duplicate columns")
    df.columns = columns
    missing_columns = {"question_number", "correct_option"} - set(df.columns)
    if missing_columns:
        raise HTTPException(
            status_code=400,
            detail=(
                "Answer key requires question_number (or S.NO / Q.No) and correct_option (or Correct Answer / Answer) columns; "
                "optional columns are marks and negative_marks."
            ),
        )

    rows = []
    errors = []
    for row_index, row in df.iterrows():
        if all(not _answer_key_cell(row, column) for column in df.columns):
            continue
        row_number = row_index + 2
        number_value = _answer_key_cell(row, "question_number")
        correct_option = _answer_key_cell(row, "correct_option").upper()
        try:
            question_number_decimal = Decimal(number_value)
            if not question_number_decimal.is_finite() or question_number_decimal != question_number_decimal.to_integral_value():
                raise InvalidOperation
            question_number = int(question_number_decimal)
        except (InvalidOperation, ValueError):
            errors.append(f"Row {row_number}: question_number must be an integer.")
            continue
        if question_number < 1 or question_number > exam.total_questions:
            errors.append(f"Row {row_number}: question_number must be between 1 and {exam.total_questions}.")
            continue
        if correct_option not in {"A", "B", "C", "D"}:
            errors.append(f"Row {row_number}: correct_option must be A, B, C, or D.")
            continue
        rows.append(
            {
                "question_number": question_number,
                "correct_option": correct_option,
                "marks_text": _answer_key_cell(row, "marks"),
                "negative_marks_text": _answer_key_cell(row, "negative_marks"),
            }
        )

    if errors:
        raise HTTPException(status_code=400, detail="No answer key was imported. " + " ".join(errors[:5]))
    if len(rows) != exam.total_questions:
        raise HTTPException(
            status_code=400,
            detail=f"Answer key must contain exactly {exam.total_questions} question rows; found {len(rows)}.",
        )
    question_numbers = [row["question_number"] for row in rows]
    if len(set(question_numbers)) != len(question_numbers):
        raise HTTPException(status_code=400, detail="Answer key has duplicate question_number values.")
    if set(question_numbers) != set(range(1, exam.total_questions + 1)):
        raise HTTPException(
            status_code=400,
            detail=f"Answer key must number every question from 1 to {exam.total_questions}.",
        )

    has_marks = [bool(row["marks_text"]) for row in rows]
    if any(has_marks) and not all(has_marks):
        raise HTTPException(
            status_code=400,
            detail="Either provide marks for every answer-key row or leave the marks column empty.",
        )
    if not any(has_marks):
        default_marks = _split_total_marks(Decimal(exam.total_marks), exam.total_questions)
        for row in rows:
            row["marks"] = default_marks[row["question_number"] - 1]
    else:
        for row in rows:
            try:
                row["marks"] = Decimal(row["marks_text"])
            except InvalidOperation:
                raise HTTPException(status_code=400, detail="Each marks value must be a positive number.")
            if not row["marks"].is_finite() or row["marks"] <= 0:
                raise HTTPException(status_code=400, detail="Each marks value must be a positive number.")
        if sum((row["marks"] for row in rows), Decimal("0")) != Decimal(exam.total_marks):
            raise HTTPException(
                status_code=400,
                detail=f"Answer-key marks must add up to the exam total of {exam.total_marks}.",
            )

    for row in rows:
        try:
            negative_marks = Decimal(row["negative_marks_text"] or "0")
        except InvalidOperation:
            raise HTTPException(status_code=400, detail="Each negative_marks value must be zero or a positive number.")
        if not negative_marks.is_finite() or negative_marks < 0:
            raise HTTPException(status_code=400, detail="Each negative_marks value must be zero or a positive number.")
        row["negative_marks"] = negative_marks

    db.query(ExamPaperAnswerKey).filter(ExamPaperAnswerKey.exam_id == exam.id).delete(
        synchronize_session=False
    )
    for row in rows:
        qdata = parsed_questions.get(row["question_number"], {})
        db.add(
            ExamPaperAnswerKey(
                exam_id=exam.id,
                question_number=row["question_number"],
                question_text=qdata.get("question_text") or None,
                option_a=qdata.get("option_a") or None,
                option_b=qdata.get("option_b") or None,
                option_c=qdata.get("option_c") or None,
                option_d=qdata.get("option_d") or None,
                correct_option=row["correct_option"],
                marks=row["marks"],
                negative_marks=row["negative_marks"],
            )
        )
    record_audit_log(
        db,
        user_id=actor.id,
        action="UPLOAD_EXAM_PAPER_ANSWER_KEY",
        entity_type="Examination",
        entity_id=str(exam.id),
        new_values={"question_count": len(rows)},
    )
    db.commit()
    return {"created_count": len(rows)}


@router.get("/{exam_id}/paper")
def download_exam_paper(
    exam_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    exam = db.query(Examination).filter(Examination.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    if actor.role and actor.role.name == "EXAMINER" and exam_id not in get_assigned_exam_ids(db, actor):
        raise HTTPException(status_code=403, detail="Examiner can only access assigned examinations")
    if not exam.paper_file_path or not exam.paper_file_name:
        raise HTTPException(status_code=404, detail="No examination paper has been uploaded")

    stored_name = Path(exam.paper_file_path).name
    if stored_name != exam.paper_file_path:
        raise HTTPException(status_code=404, detail="Examination paper not found")
    stored_path = exam_papers.EXAM_PAPER_UPLOAD_DIR / stored_name
    if not stored_path.is_file():
        raise HTTPException(status_code=404, detail="Examination paper file is missing")

    extension = stored_path.suffix.lower()
    media_type = exam_papers.EXAM_PAPER_TYPES.get(extension, ("application/octet-stream", b""))[0]
    return FileResponse(stored_path, media_type=media_type, filename=exam.paper_file_name)


@router.put("/{exam_id}")
def update_exam(
    exam_id: int,
    payload: ExamUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    if actor.role and actor.role.name == "EXAMINER" and exam_id not in get_assigned_exam_ids(db, actor):
        raise HTTPException(status_code=403, detail="Examiner can only modify assigned examinations")
    exam = db.query(Examination).filter(Examination.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    updates = payload.model_dump(exclude_unset=True)
    has_attempt = (
        db.query(StudentExaminationAttempt.id)
        .filter(StudentExaminationAttempt.exam_id == exam.id)
        .first()
    )
    if has_attempt:
        raise HTTPException(status_code=409, detail="An examination cannot be edited after a candidate attempt has started")

    start_window = updates.get("start_window", exam.start_window)
    end_window = updates.get("end_window", exam.end_window)
    if end_window <= start_window:
        raise HTTPException(status_code=400, detail="end_window must be after start_window")

    total_marks = updates.get("total_marks", exam.total_marks)
    passing_marks = updates.get("passing_marks", exam.passing_marks)
    if passing_marks > total_marks:
        raise HTTPException(status_code=400, detail="passing_marks cannot exceed total_marks")

    score_structure_changed = any(
        field in updates and updates[field] != getattr(exam, field)
        for field in ("total_questions", "total_marks")
    )
    answer_key_count = (
        db.query(func.count(ExamPaperAnswerKey.id))
        .filter(ExamPaperAnswerKey.exam_id == exam.id)
        .scalar()
    )
    if score_structure_changed and answer_key_count:
        raise HTTPException(
            status_code=409,
            detail="Question count and total marks cannot change while an answer key is uploaded. Create a new exam for a different score structure.",
        )

    question_rules = updates.pop("question_rules", None)
    if question_rules is not None:
        category_ids = {rule["category_id"] for rule in question_rules}
        existing_category_ids = {
            row[0]
            for row in db.query(ExaminationCategory.id)
            .filter(ExaminationCategory.id.in_(category_ids))
            .all()
        }
        if category_ids != existing_category_ids:
            raise HTTPException(status_code=400, detail="One or more question-rule categories do not exist")

    for k, v in updates.items():
        setattr(exam, k, v)
    if question_rules is not None:
        db.query(ExaminationQuestionRule).filter(
            ExaminationQuestionRule.exam_id == exam.id
        ).delete(synchronize_session=False)
        for rule in question_rules:
            db.add(
                ExaminationQuestionRule(
                    exam_id=exam.id,
                    category_id=rule["category_id"],
                    difficulty=rule["difficulty"],
                    question_count=rule["question_count"],
                )
            )
    record_audit_log(db, user_id=actor.id, action="UPDATE_EXAM", entity_type="Examination", entity_id=str(exam.id))
    db.commit()
    return {"message": "Examination updated"}


@router.post("/{exam_id}/publish")
def publish_exam(
    exam_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    exam = db.query(Examination).filter(Examination.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    exam.is_published = True
    exam.status = "PUBLISHED"
    record_audit_log(db, user_id=actor.id, action="PUBLISH_EXAM", entity_type="Examination", entity_id=str(exam.id))
    db.commit()
    return {"message": "Examination published"}


@router.post("/{exam_id}/archive")
def archive_exam(
    exam_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    exam = db.query(Examination).filter(Examination.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    if not exam.is_published or exam.status == "ARCHIVED":
        raise HTTPException(status_code=409, detail="Only published examinations can be archived")
    if exam.end_window > exam_schedule_now():
        raise HTTPException(status_code=409, detail="An examination can only be archived after its window ends")
    active_attempt = (
        db.query(StudentExaminationAttempt.id)
        .filter(
            StudentExaminationAttempt.exam_id == exam_id,
            StudentExaminationAttempt.status == "IN_PROGRESS",
        )
        .first()
    )
    if active_attempt:
        raise HTTPException(status_code=409, detail="This examination has an attempt in progress and cannot be archived")

    exam.is_published = False
    exam.status = "ARCHIVED"
    record_audit_log(
        db,
        user_id=actor.id,
        action="ARCHIVE_EXAM",
        entity_type="Examination",
        entity_id=str(exam.id),
    )
    db.commit()
    return {"message": "Examination deleted from the application; its database records were retained."}


@router.post("/{exam_id}/restore")
def restore_exam(
    exam_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    exam = db.query(Examination).filter(Examination.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    if exam.status != "ARCHIVED":
        raise HTTPException(status_code=409, detail="Only archived examinations can be restored")

    exam.is_published = True
    exam.status = "PUBLISHED"
    record_audit_log(
        db,
        user_id=actor.id,
        action="RESTORE_EXAM",
        entity_type="Examination",
        entity_id=str(exam.id),
    )
    db.commit()
    return {"message": "Examination restored"}


@router.post("/{exam_id}/assign-students")
def assign_students_to_exam(
    exam_id: int,
    payload: AssignStudentsRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    exam = db.query(Examination).filter(Examination.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    added = 0
    for sid in payload.student_ids:
        exists = (
            db.query(StudentExaminationAssignment)
            .filter(
                StudentExaminationAssignment.exam_id == exam_id,
                StudentExaminationAssignment.student_id == sid,
            )
            .first()
        )
        if not exists:
            db.add(
                StudentExaminationAssignment(
                    exam_id=exam_id,
                    student_id=sid,
                    assigned_by=actor.id,
                )
            )
            added += 1
    record_audit_log(
        db,
        user_id=actor.id,
        action="ASSIGN_STUDENTS_EXAM",
        entity_type="Examination",
        entity_id=str(exam_id),
        new_values={"added": added},
    )
    db.commit()
    return {"assigned_count": added}


@router.get("/examiners/list")
def list_examiners(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .filter(Role.name == "EXAMINER", User.is_active == True)
        .order_by(User.full_name.asc())
        .all()
    )
    return [
        {"id": u.id, "full_name": u.full_name, "email": u.email, "employee_code": u.employee_code}
        for u in rows
    ]


@router.post("/{exam_id}/assign-examiners")
def assign_examiners_to_exam(
    exam_id: int,
    payload: AssignExaminersRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    exam = db.query(Examination).filter(Examination.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    added = 0
    for uid in payload.examiner_ids:
        exists = (
            db.query(ExamExaminerAssignment)
            .filter(ExamExaminerAssignment.exam_id == exam_id, ExamExaminerAssignment.user_id == uid)
            .first()
        )
        if not exists:
            db.add(ExamExaminerAssignment(exam_id=exam_id, user_id=uid, assigned_by=actor.id))
            added += 1
    record_audit_log(db, user_id=actor.id, action="ASSIGN_EXAMINERS", entity_type="Examination", entity_id=str(exam_id))
    db.commit()
    return {"assigned_count": added}
