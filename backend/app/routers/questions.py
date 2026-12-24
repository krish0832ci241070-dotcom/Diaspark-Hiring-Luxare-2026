from decimal import Decimal, InvalidOperation
from io import BytesIO
import re
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
import pandas as pd
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.auth import User
from app.models.examination import ExaminationCategory, Question, QuestionOption
from app.schemas.common import QuestionCreate, QuestionUpdate
from app.security.dependencies import get_assigned_exam_ids, require_roles
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/questions", tags=["Question Bank"])
QUESTION_IMPORT_HEADERS = (
    "category, question_text, option_a, option_b, option_c, option_d, correct_option"
)


def _normalize_question_import_header(value: object) -> str:
    header = re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")
    return {
        "question": "question_text",
        "correct_answer": "correct_option",
        "answer_key": "correct_option",
        "category_name": "category",
    }.get(header, header)


def _question_import_cell(row: pd.Series, column: str) -> str:
    if column not in row.index:
        return ""
    value = row[column]
    return "" if pd.isna(value) else str(value).strip()


def _ensure_question_access(db: Session, user: User) -> None:
    if user.role and user.role.name == "EXAMINER" and not get_assigned_exam_ids(db, user):
        raise HTTPException(status_code=403, detail="Examiner has no assigned examinations")


@router.get("/categories")
def list_categories(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    _ensure_question_access(db, user)
    cats = db.query(ExaminationCategory).order_by(ExaminationCategory.name.asc()).all()
    return [{"id": c.id, "name": c.name, "slug": c.slug} for c in cats]


@router.get("")
def list_questions(
    category_id: Optional[int] = None,
    difficulty: Optional[str] = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    _ensure_question_access(db, user)
    q = db.query(Question, ExaminationCategory).join(
        ExaminationCategory, Question.category_id == ExaminationCategory.id
    )
    if category_id:
        q = q.filter(Question.category_id == category_id)
    if difficulty:
        q = q.filter(Question.difficulty == difficulty)
    rows = q.filter(Question.is_active == True).order_by(Question.created_at.desc()).all()
    return [
        {
            "id": ques.id,
            "category_id": ques.category_id,
            "category_name": cat.name,
            "question_text": ques.question_text,
            "difficulty": ques.difficulty,
            "marks": float(ques.marks),
            "negative_marks": float(ques.negative_marks),
            "explanation": ques.explanation,
            "options": [
                {
                    "id": o.id,
                    "option_label": o.option_label,
                    "option_text": o.option_text,
                    "is_correct": o.is_correct,
                }
                for o in sorted(ques.options, key=lambda x: x.option_label)
            ],
        }
        for ques, cat in rows
    ]


@router.post("", status_code=201)
def create_question(
    payload: QuestionCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    _ensure_question_access(db, actor)
    if sum(1 for o in payload.options if o.is_correct) != 1:
        raise HTTPException(status_code=400, detail="Exactly one option must be marked correct")
    q = Question(
        category_id=payload.category_id,
        question_text=payload.question_text,
        difficulty=payload.difficulty,
        marks=payload.marks,
        negative_marks=payload.negative_marks,
        explanation=payload.explanation,
        created_by=actor.id,
    )
    db.add(q)
    db.flush()
    for o in payload.options:
        db.add(
            QuestionOption(
                question_id=q.id,
                option_label=o.option_label,
                option_text=o.option_text,
                is_correct=o.is_correct,
            )
        )
    record_audit_log(db, user_id=actor.id, action="CREATE_QUESTION", entity_type="Question", entity_id=str(q.id))
    db.commit()
    return {"id": q.id}


@router.put("/{question_id}")
def update_question(
    question_id: int,
    payload: QuestionUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    _ensure_question_access(db, actor)
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")
    data = payload.model_dump(exclude_unset=True)
    options = data.pop("options", None)
    for k, v in data.items():
        setattr(q, k, v)
    if options is not None:
        db.query(QuestionOption).filter(QuestionOption.question_id == q.id).delete()
        for o in options:
            db.add(QuestionOption(question_id=q.id, **o))
    record_audit_log(db, user_id=actor.id, action="UPDATE_QUESTION", entity_type="Question", entity_id=str(q.id))
    db.commit()
    return {"message": "Question updated"}


@router.delete("/{question_id}")
def delete_question(
    question_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN", "EXAMINER")),
):
    _ensure_question_access(db, actor)
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")
    q.is_active = False
    record_audit_log(db, user_id=actor.id, action="DEACTIVATE_QUESTION", entity_type="Question", entity_id=str(q.id))
    db.commit()
    return {"message": "Question deactivated"}


@router.post("/import-excel")
async def import_questions_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    content = await file.read()
    try:
        df = pd.read_excel(BytesIO(content))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid Excel file: {exc}")

    normalized_headers = [_normalize_question_import_header(column) for column in df.columns]
    if len(set(normalized_headers)) != len(normalized_headers):
        raise HTTPException(
            status_code=400,
            detail="Excel has duplicate columns after header normalization. Keep one column for each question field.",
        )
    df.columns = normalized_headers
    required_headers = {
        "category",
        "question_text",
        "option_a",
        "option_b",
        "option_c",
        "option_d",
        "correct_option",
    }
    missing_headers = sorted(required_headers - set(df.columns))
    if missing_headers:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Excel is missing required columns: {', '.join(missing_headers)}. "
                f"Required headers: {QUESTION_IMPORT_HEADERS}. "
                "Column names may use spaces or underscores."
            ),
        )

    categories = {
        " ".join(category.name.casefold().split()): category.id
        for category in db.query(ExaminationCategory).all()
    }
    parsed_rows = []
    row_errors = []
    for row_index, row in df.iterrows():
        if all(not _question_import_cell(row, column) for column in df.columns):
            continue

        row_number = row_index + 2
        category_name = " ".join(_question_import_cell(row, "category").casefold().split())
        category_id = categories.get(category_name)
        question_text = _question_import_cell(row, "question_text")
        correct_option = _question_import_cell(row, "correct_option").upper()
        difficulty = _question_import_cell(row, "difficulty").upper() or "MEDIUM"
        row_issues = []

        if not category_id:
            row_issues.append("category must match a Question Bank category")
        if not question_text:
            row_issues.append("question_text is required")

        options = {
            label: _question_import_cell(row, f"option_{label.lower()}")
            for label in "ABCD"
        }
        if any(not option_text for option_text in options.values()):
            row_issues.append("all four option columns must contain text")
        if correct_option not in options:
            row_issues.append("correct_option must be A, B, C, or D")
        if difficulty not in {"EASY", "MEDIUM", "HARD"}:
            row_issues.append("difficulty must be EASY, MEDIUM, or HARD")

        try:
            marks = Decimal(_question_import_cell(row, "marks") or "1")
            if not marks.is_finite() or marks <= 0:
                row_issues.append("marks must be a positive number")
        except InvalidOperation:
            marks = Decimal("1")
            row_issues.append("marks must be a positive number")

        try:
            negative_marks = Decimal(_question_import_cell(row, "negative_marks") or "0")
            if not negative_marks.is_finite() or negative_marks < 0:
                row_issues.append("negative_marks must be zero or a positive number")
        except InvalidOperation:
            negative_marks = Decimal("0")
            row_issues.append("negative_marks must be zero or a positive number")

        if row_issues:
            row_errors.append(f"Row {row_number}: {'; '.join(row_issues)}")
            continue

        explanation = _question_import_cell(row, "explanation") or None
        parsed_rows.append(
            {
                "category_id": category_id,
                "question_text": question_text,
                "difficulty": difficulty,
                "marks": marks,
                "negative_marks": negative_marks,
                "explanation": explanation,
                "options": options,
                "correct_option": correct_option,
            }
        )

    if row_errors:
        displayed_errors = row_errors[:5]
        remaining_count = len(row_errors) - len(displayed_errors)
        detail = "No questions were imported. " + " ".join(displayed_errors)
        if remaining_count:
            detail += f" And {remaining_count} more row(s) need correction."
        raise HTTPException(status_code=400, detail=detail)
    if not parsed_rows:
        raise HTTPException(
            status_code=400,
            detail="No question rows found. Add question data below the Excel header row.",
        )

    for item in parsed_rows:
        q = Question(
            category_id=item["category_id"],
            question_text=item["question_text"],
            difficulty=item["difficulty"],
            marks=item["marks"],
            negative_marks=item["negative_marks"],
            explanation=item["explanation"],
            created_by=actor.id,
        )
        db.add(q)
        db.flush()
        for label, option_text in item["options"].items():
            db.add(
                QuestionOption(
                    question_id=q.id,
                    option_label=label,
                    option_text=option_text,
                    is_correct=(label == item["correct_option"]),
                )
            )

    record_audit_log(
        db,
        user_id=actor.id,
        action="IMPORT_QUESTIONS_EXCEL",
        entity_type="Question",
        new_values={"created": len(parsed_rows)},
    )
    db.commit()
    return {"created_count": len(parsed_rows)}
