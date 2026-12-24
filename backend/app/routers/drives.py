import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.auth import User
from app.models.recruitment import CampusDrive, DriveCollege, StudentDriveRegistration
from app.schemas.common import AssignStudentsRequest, DriveCreate, DriveUpdate
from app.security.dependencies import require_roles
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/drives", tags=["Campus Drives"])


@router.get("")
def list_drives(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    drives = db.query(CampusDrive).order_by(CampusDrive.drive_date.desc()).all()
    return [
        {
            "id": d.id,
            "drive_code": d.drive_code,
            "title": d.title,
            "description": d.description,
            "drive_date": d.drive_date.isoformat(),
            "location": d.location,
            "eligible_branches": json.loads(d.eligible_branches_json or "[]"),
            "eligible_years": json.loads(d.eligible_years_json or "[]"),
            "registration_limit": d.registration_limit,
            "rounds_config": json.loads(d.rounds_config_json or "[]"),
            "is_active": d.is_active,
        }
        for d in drives
    ]


@router.post("", status_code=201)
def create_drive(
    payload: DriveCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    if db.query(CampusDrive).filter(CampusDrive.drive_code == payload.drive_code).first():
        raise HTTPException(status_code=400, detail="Drive code already exists")

    drive = CampusDrive(
        drive_code=payload.drive_code,
        title=payload.title,
        description=payload.description,
        drive_date=payload.drive_date,
        location=payload.location,
        eligible_branches_json=json.dumps(payload.eligible_branches),
        eligible_years_json=json.dumps(payload.eligible_years),
        registration_limit=payload.registration_limit,
        rounds_config_json=json.dumps(payload.rounds_config),
        created_by=actor.id,
    )
    db.add(drive)
    db.flush()

    for cid in payload.college_ids:
        db.add(DriveCollege(drive_id=drive.id, college_id=cid))

    record_audit_log(db, user_id=actor.id, action="CREATE_DRIVE", entity_type="CampusDrive", entity_id=str(drive.id))
    db.commit()
    return {"id": drive.id, "drive_code": drive.drive_code}


@router.put("/{drive_id}")
def update_drive(
    drive_id: int,
    payload: DriveUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    drive = db.query(CampusDrive).filter(CampusDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")
    data = payload.model_dump(exclude_unset=True)
    if "eligible_branches" in data:
        drive.eligible_branches_json = json.dumps(data.pop("eligible_branches"))
    if "eligible_years" in data:
        drive.eligible_years_json = json.dumps(data.pop("eligible_years"))
    if "rounds_config" in data:
        drive.rounds_config_json = json.dumps(data.pop("rounds_config"))
    for k, v in data.items():
        setattr(drive, k, v)
    record_audit_log(db, user_id=actor.id, action="UPDATE_DRIVE", entity_type="CampusDrive", entity_id=str(drive.id))
    db.commit()
    return {"message": "Drive updated"}


@router.post("/{drive_id}/assign-students")
def assign_students_to_drive(
    drive_id: int,
    payload: AssignStudentsRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SUPER_ADMIN", "HR_ADMIN")),
):
    drive = db.query(CampusDrive).filter(CampusDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")
    added = 0
    for sid in payload.student_ids:
        exists = (
            db.query(StudentDriveRegistration)
            .filter(
                StudentDriveRegistration.drive_id == drive_id,
                StudentDriveRegistration.student_id == sid,
            )
            .first()
        )
        if not exists:
            db.add(StudentDriveRegistration(drive_id=drive_id, student_id=sid))
            added += 1
    record_audit_log(
        db,
        user_id=actor.id,
        action="ASSIGN_STUDENTS_DRIVE",
        entity_type="CampusDrive",
        entity_id=str(drive_id),
        new_values={"added": added},
    )
    db.commit()
    return {"assigned_count": added}
