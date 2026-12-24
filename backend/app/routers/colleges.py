import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.auth import User
from app.models.recruitment import College
from app.schemas.common import CollegeCreate, CollegeUpdate
from app.security.dependencies import require_roles
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/colleges", tags=["Colleges"])


@router.get("/public", response_model=None)
def list_colleges_public(db: Session = Depends(get_db)):
    """Public endpoint — returns only id and name for student self-registration dropdown."""
    rows = (
        db.query(College.id, College.name)
        .filter(College.is_active == True)
        .order_by(College.name.asc())
        .all()
    )
    return [{"id": r.id, "name": r.name} for r in rows]


@router.get("")
def list_colleges(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    rows = db.query(College).order_by(College.name.asc()).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "code": c.code,
            "city": c.city,
            "state": c.state,
            "address": c.address,
            "tpo_name": c.tpo_name,
            "tpo_email": c.tpo_email,
            "tpo_phone": c.tpo_phone,
            "is_active": c.is_active,
        }
        for c in rows
    ]


@router.post("", status_code=201)
def create_college(
    payload: CollegeCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    if db.query(College).filter(College.code == payload.code.strip()).first():
        raise HTTPException(status_code=400, detail="College code already exists")
    college = College(**payload.model_dump())
    db.add(college)
    db.flush()
    record_audit_log(db, user_id=user.id, action="CREATE_COLLEGE", entity_type="College", entity_id=str(college.id))
    db.commit()
    return {"id": college.id, "name": college.name, "code": college.code}


@router.put("/{college_id}")
def update_college(
    college_id: int,
    payload: CollegeUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    college = db.query(College).filter(College.id == college_id).first()
    if not college:
        raise HTTPException(status_code=404, detail="College not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(college, k, v)
    record_audit_log(db, user_id=user.id, action="UPDATE_COLLEGE", entity_type="College", entity_id=str(college.id))
    db.commit()
    return {"message": "College updated"}


@router.delete("/{college_id}")
def delete_college(
    college_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    college = db.query(College).filter(College.id == college_id).first()
    if not college:
        raise HTTPException(status_code=404, detail="College not found")
    college.is_active = False
    record_audit_log(db, user_id=user.id, action="DEACTIVATE_COLLEGE", entity_type="College", entity_id=str(college.id))
    db.commit()
    return {"message": "College deactivated"}
