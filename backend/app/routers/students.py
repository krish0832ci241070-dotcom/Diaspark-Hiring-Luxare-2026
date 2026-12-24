import json
from io import BytesIO
from decimal import Decimal
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database.session import get_db, utc_now
from app.models.auth import Role, User, UserSession
from app.models.examination import Examination, StudentExaminationAssignment
from app.models.recruitment import College, Student, StudentProfileChangeRequest
from app.schemas.common import (
    StudentCreate,
    StudentProfileChangeReviewRequest,
    StudentUpdate,
)
from app.security.dependencies import require_roles
from app.security.password import hash_password
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/students", tags=["Students"])
PROFILE_CHANGE_FIELDS = (
    "full_name",
    "mobile_number",
    "college_id",
    "registration_number",
    "branch",
    "academic_year",
    "graduation_year",
    "cgpa",
    "semester",
    "marks_10th",
    "marks_12th",
)


def _next_student_code(db: Session) -> str:
    existing_codes = {
        code
        for (code,) in db.query(Student.student_code)
        .filter(Student.student_code.like("STU-2026-%"))
        .all()
    }
    sequence = 1
    for code in existing_codes:
        try:
            sequence = max(sequence, int(code.rsplit("-", 1)[1]) + 1)
        except ValueError:
            continue
    candidate_code = f"STU-2026-{sequence:04d}"
    while candidate_code in existing_codes:
        sequence += 1
        candidate_code = f"STU-2026-{sequence:04d}"
    return candidate_code


@router.get("")
def list_students(
    search: Optional[str] = None,
    college_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    q = (
        db.query(Student, College, User)
        .join(College, Student.college_id == College.id)
        .join(User, Student.user_id == User.id)
    )
    if college_id:
        q = q.filter(Student.college_id == college_id)
    if search:
        like = f"%{search}%"
        q = q.filter(
            (Student.full_name.ilike(like))
            | (Student.email.ilike(like))
            | (Student.student_code.ilike(like))
        )
    rows = q.order_by(Student.created_at.desc()).all()
    student_ids = [student.id for student, _, _ in rows]
    assigned_exam_ids = {}
    if student_ids:
        assignments = (
            db.query(
                StudentExaminationAssignment.student_id,
                StudentExaminationAssignment.exam_id,
            )
            .filter(StudentExaminationAssignment.student_id.in_(student_ids))
            .all()
        )
        for student_id, exam_id in assignments:
            assigned_exam_ids.setdefault(student_id, []).append(exam_id)

    return [
        {
            "id": s.id,
            "student_code": s.student_code,
            "registration_number": s.registration_number,
            "full_name": s.full_name,
            "email": s.email,
            "mobile_number": s.mobile_number,
            "college_id": s.college_id,
            "college_name": c.name,
            "branch": s.branch,
            "academic_year": s.academic_year,
            "graduation_year": s.graduation_year,
            "cgpa": float(s.cgpa) if s.cgpa is not None else None,
            "semester": s.semester,
            "marks_10th": float(s.marks_10th) if s.marks_10th is not None else None,
            "marks_12th": float(s.marks_12th) if s.marks_12th is not None else None,
            "resume_url": s.resume_url,
            "is_active": s.is_active,
            "account_status": u.account_status,
            "assigned_exam_ids": assigned_exam_ids.get(s.id, []),
            "created_at": f"{s.created_at.isoformat()}Z",
        }
        for s, c, u in rows
    ]


@router.post("", status_code=201)
def create_student(
    payload: StudentCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    college = None
    if payload.college_id:
        college = db.query(College).filter(College.id == payload.college_id).first()
    elif payload.college_name and payload.college_name.strip():
        cname = payload.college_name.strip()
        college = db.query(College).filter(College.name.ilike(cname)).first()
        if not college:
            code_base = "".join(ch for ch in cname.upper() if ch.isalnum())[:12] or "CLG"
            code = code_base
            idx = 1
            while db.query(College).filter(College.code == code).first():
                idx += 1
                code = f"{code_base[:8]}{idx}"
            college = College(name=cname, code=code, city="Indore", state="Madhya Pradesh")
            db.add(college)
            db.flush()
    if not college:
        raise HTTPException(status_code=404, detail="College is required (select or enter college name)")

    candidate_code = (payload.student_code or "").strip() or _next_student_code(db)
    if db.query(Student).filter(Student.student_code == candidate_code).first():
        raise HTTPException(status_code=400, detail="Candidate ID already exists")

    reg_number = (payload.registration_number or "").strip() or candidate_code
    is_active = payload.account_status == "ACTIVE"

    student_role = db.query(Role).filter(Role.name == "STUDENT").first()
    if not student_role:
        raise HTTPException(status_code=500, detail="STUDENT role missing")

    user = User(
        role_id=student_role.id,
        full_name=payload.full_name,
        email=email,
        mobile=payload.mobile_number,
        password_hash=hash_password(payload.password),
        account_status=payload.account_status,
        created_by=actor.id,
        is_active=is_active,
    )
    db.add(user)
    db.flush()

    student = Student(
        user_id=user.id,
        college_id=college.id,
        student_code=candidate_code,
        registration_number=reg_number,
        full_name=payload.full_name,
        email=email,
        mobile_number=payload.mobile_number,
        branch=payload.branch,
        academic_year=payload.academic_year,
        graduation_year=payload.graduation_year,
        cgpa=payload.cgpa,
        semester=payload.semester,
        marks_10th=payload.marks_10th,
        marks_12th=payload.marks_12th,
        resume_url=payload.resume_url,
        is_active=is_active,
    )
    db.add(student)
    db.flush()

    if payload.assigned_exam_id:
        exam = db.query(Examination).filter(Examination.id == payload.assigned_exam_id).first()
        if not exam:
            raise HTTPException(status_code=404, detail="Assigned examination not found")
        db.add(
            StudentExaminationAssignment(
                exam_id=exam.id,
                student_id=student.id,
                assigned_by=actor.id,
            )
        )

    record_audit_log(db, user_id=actor.id, action="CREATE_STUDENT", entity_type="Student", entity_id=str(student.id))
    db.commit()
    return {"id": student.id, "student_code": student.student_code, "account_status": payload.account_status}


@router.get("/{student_id}")
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    row = (
        db.query(Student, College)
        .join(College, Student.college_id == College.id)
        .filter(Student.id == student_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Student not found")
    s, c = row
    return {
        "id": s.id,
        "student_code": s.student_code,
        "full_name": s.full_name,
        "email": s.email,
        "mobile_number": s.mobile_number,
        "college_name": c.name,
        "branch": s.branch,
        "academic_year": s.academic_year,
        "graduation_year": s.graduation_year,
        "registration_number": s.registration_number,
        "cgpa": float(s.cgpa) if s.cgpa is not None else None,
        "semester": s.semester,
        "marks_10th": float(s.marks_10th) if s.marks_10th is not None else None,
        "marks_12th": float(s.marks_12th) if s.marks_12th is not None else None,
        "resume_url": s.resume_url,
        "is_active": s.is_active,
    }


@router.get("/profile-change-requests/pending")
def list_profile_change_requests(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = (
        db.query(StudentProfileChangeRequest, Student)
        .join(Student, StudentProfileChangeRequest.student_id == Student.id)
        .filter(StudentProfileChangeRequest.status == "PENDING")
        .order_by(StudentProfileChangeRequest.created_at.asc())
        .all()
    )
    requests = []
    for change_request, student in rows:
        current_college = db.query(College).filter(College.id == student.college_id).first()
        proposed_values = json.loads(change_request.proposed_values_json)
        proposed_college = db.query(College).filter(
            College.id == int(proposed_values["college_id"])
        ).first()
        requests.append({
            "id": change_request.id,
            "student_id": student.id,
            "student_code": student.student_code,
            "full_name": student.full_name,
            "email": student.email,
            "submitted_at": change_request.created_at.isoformat(),
            "current_values": {
                "full_name": student.full_name,
                "mobile_number": student.mobile_number,
                "college_id": student.college_id,
                "college_name": current_college.name if current_college else "",
                "registration_number": student.registration_number,
                "branch": student.branch,
                "academic_year": student.academic_year,
                "graduation_year": student.graduation_year,
                "cgpa": float(student.cgpa) if student.cgpa is not None else None,
                "semester": student.semester,
                "marks_10th": float(student.marks_10th) if student.marks_10th is not None else None,
                "marks_12th": float(student.marks_12th) if student.marks_12th is not None else None,
            },
            "proposed_values": {
                **proposed_values,
                "college_id": proposed_values["college_id"],
                "college_name": proposed_college.name if proposed_college else "",
            },
        })
    return requests


@router.put("/profile-change-requests/{request_id}")
def review_profile_change_request(
    request_id: int,
    payload: StudentProfileChangeReviewRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    change_request = (
        db.query(StudentProfileChangeRequest)
        .filter(StudentProfileChangeRequest.id == request_id)
        .first()
    )
    if not change_request:
        raise HTTPException(status_code=404, detail="Profile change request not found")
    if change_request.status != "PENDING":
        raise HTTPException(status_code=409, detail="Profile change request has already been reviewed")

    student = db.query(Student).filter(Student.id == change_request.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Candidate profile no longer exists")

    proposed_values = json.loads(change_request.proposed_values_json)
    if payload.decision == "APPROVE":
        proposed_college_id = int(proposed_values["college_id"])
        college = (
            db.query(College)
            .filter(College.id == proposed_college_id, College.is_active == True)
            .first()
        )
        if not college:
            raise HTTPException(
                status_code=409,
                detail="The requested college is no longer active; reject the request and ask the candidate to resubmit.",
            )

        for field in PROFILE_CHANGE_FIELDS:
            if field not in proposed_values:
                continue
            value = proposed_values[field]
            if field in {"cgpa", "marks_10th", "marks_12th"}:
                value = Decimal(str(value))
            elif field == "college_id":
                value = proposed_college_id
            setattr(student, field, value)

        user = db.query(User).filter(User.id == student.user_id).first()
        if user:
            user.full_name = student.full_name
            user.mobile = student.mobile_number

    change_request.status = "APPROVED" if payload.decision == "APPROVE" else "REJECTED"
    change_request.reviewed_by = actor.id
    change_request.reviewed_at = utc_now()
    change_request.review_note = payload.review_note
    record_audit_log(
        db,
        user_id=actor.id,
        action=f"{payload.decision}_STUDENT_PROFILE_CHANGE",
        entity_type="StudentProfileChangeRequest",
        entity_id=str(change_request.id),
        new_values={
            "student_id": student.id,
            "decision": payload.decision,
            "proposed_values": proposed_values,
            "review_note": payload.review_note,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Profile update conflicts with an existing candidate record",
        ) from exc
    return {"message": f"Profile change request {change_request.status.lower()}"}


@router.put("/{student_id}")
def update_student(
    student_id: int,
    payload: StudentUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    s = db.query(Student).filter(Student.id == student_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Student not found")
    data = payload.model_dump(exclude_unset=True)
    account_status = data.pop("account_status", None)
    if account_status is not None:
        data["is_active"] = account_status == "ACTIVE"
    for k, v in data.items():
        setattr(s, k, v)
    if "is_active" in data:
        u = db.query(User).filter(User.id == s.user_id).first()
        if u:
            u.is_active = bool(data["is_active"])
            u.account_status = "ACTIVE" if data["is_active"] else "INACTIVE"
            if not data["is_active"]:
                db.query(UserSession).filter(
                    UserSession.user_id == u.id, UserSession.is_active == True
                ).update({"is_active": False, "revoked_at": utc_now()})
    record_audit_log(db, user_id=actor.id, action="UPDATE_STUDENT", entity_type="Student", entity_id=str(s.id))
    db.commit()
    return {"message": "Student updated"}


@router.post("/import-excel")
async def import_students_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    content = await file.read()
    try:
        df = pd.read_excel(BytesIO(content))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid Excel file: {exc}")

    student_role = db.query(Role).filter(Role.name == "STUDENT").first()
    created_count = 0
    skipped_count = 0

    for _, row in df.iterrows():
        email = str(row.get("email", "")).strip().lower()
        if not email or "@" not in email:
            skipped_count += 1
            continue
        if db.query(User).filter(User.email == email).first():
            skipped_count += 1
            continue
        college_code = str(row.get("college_code", "")).strip()
        college = db.query(College).filter(College.code == college_code).first()
        if not college:
            skipped_count += 1
            continue

        raw_pwd = row.get("password")
        if pd.isna(raw_pwd) or not str(raw_pwd).strip():
            skipped_count += 1
            continue
        raw_pwd = str(raw_pwd).strip()
        user = User(
            role_id=student_role.id,
            full_name=str(row.get("full_name", "Candidate")).strip(),
            email=email,
            mobile=str(row.get("mobile_number", "")).strip(),
            password_hash=hash_password(raw_pwd),
        )
        db.add(user)
        db.flush()

        stu = Student(
            user_id=user.id,
            college_id=college.id,
            student_code=_next_student_code(db),
            registration_number=str(row.get("registration_number", f"REG-{created_count+1}")).strip(),
            full_name=user.full_name,
            email=email,
            mobile_number=str(row.get("mobile_number", "0000000000")).strip(),
            branch=str(row.get("branch", "Computer Science")).strip(),
            academic_year=str(row.get("academic_year", "Final Year")).strip(),
            graduation_year=int(row.get("graduation_year", 2026)),
        )
        db.add(stu)
        db.flush()
        created_count += 1

    record_audit_log(
        db,
        user_id=actor.id,
        action="IMPORT_STUDENTS_EXCEL",
        entity_type="Student",
        new_values={"created": created_count, "skipped": skipped_count},
    )
    db.commit()
    return {"created_count": created_count, "skipped_count": skipped_count}
