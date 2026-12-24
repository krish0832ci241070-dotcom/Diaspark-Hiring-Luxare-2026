import json
import secrets
import uuid
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.examination import (
    AttemptQuestion,
    Examination,
    ExaminationQuestionRule,
    Question,
)

_rng = secrets.SystemRandom()


def generate_random_paper_for_attempt(
    db: Session,
    exam: Examination,
    attempt_id: int,
) -> list[AttemptQuestion]:
    """
    Server-side CSPRNG random paper generator.
    - Respects category + optional difficulty rules in examination_question_rules.
    - Falls back to active pool if rules cover fewer than exam.total_questions.
    - Guarantees zero duplicate questions in one attempt.
    - Shuffles both question order and each question's 4 option IDs.
    """
    rules = (
        db.query(ExaminationQuestionRule)
        .filter(ExaminationQuestionRule.exam_id == exam.id)
        .all()
    )

    selected_questions: list[Question] = []
    seen_ids: set[int] = set()

    for rule in rules:
        query = db.query(Question).filter(
            Question.category_id == rule.category_id,
            Question.is_active == True,
        )
        if rule.difficulty:
            query = query.filter(Question.difficulty == rule.difficulty)
        candidates = [q for q in query.all() if q.id not in seen_ids]
        if len(candidates) < rule.question_count:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Insufficient active questions in bank for category {rule.category_id} "
                    f"(needed {rule.question_count}, found {len(candidates)})."
                ),
            )
        chosen = _rng.sample(candidates, rule.question_count)
        for q in chosen:
            seen_ids.add(q.id)
            selected_questions.append(q)

    # Top up from general active bank if total_questions exceeds sum of rules
    remaining_needed = exam.total_questions - len(selected_questions)
    if remaining_needed > 0:
        pool = [
            q
            for q in db.query(Question).filter(Question.is_active == True).all()
            if q.id not in seen_ids
        ]
        if len(pool) < remaining_needed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Not enough active questions in bank to build {exam.total_questions}-question paper.",
            )
        extra = _rng.sample(pool, remaining_needed)
        for q in extra:
            seen_ids.add(q.id)
            selected_questions.append(q)

    _rng.shuffle(selected_questions)

    created_rows: list[AttemptQuestion] = []
    for order_idx, q in enumerate(selected_questions, start=1):
        option_ids = [str(opt.id) for opt in q.options]
        _rng.shuffle(option_ids)
        aq = AttemptQuestion(
            attempt_id=attempt_id,
            question_id=q.id,
            question_order=order_idx,
            option_order_json=json.dumps(option_ids),
        )
        db.add(aq)
        created_rows.append(aq)

    db.flush()
    return created_rows
