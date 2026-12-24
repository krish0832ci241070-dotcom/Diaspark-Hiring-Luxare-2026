import uuid
from typing import Callable
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.database.session import get_db, utc_now
from app.models.auth import Permission, RolePermission, User, UserSession
from app.models.examination import ExamExaminerAssignment
from app.models.recruitment import Student
from app.security.jwt_handler import decode_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    payload = decode_token(credentials.credentials, expected_type="access")
    user_id_str = payload.get("sub")
    session_jti = payload.get("jti")
    if not user_id_str or not session_jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication payload",
        )

    try:
        user_id = int(user_id_str)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication payload",
        ) from exc

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active or user.account_status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive or not found",
        )

    active_session = (
        db.query(UserSession)
        .filter(
            UserSession.user_id == user.id,
            UserSession.session_jti == session_jti,
            UserSession.is_active == True,
            UserSession.expires_at > utc_now(),
        )
        .first()
    )
    if not active_session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or logged in elsewhere",
        )

    return user


def require_roles(*allowed_roles: str) -> Callable:
    def dependency(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        role_name = current_user.role.name if current_user.role else None
        if role_name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this resource",
            )
        if role_name == "STUDENT":
            student = db.query(Student).filter(Student.user_id == current_user.id).first()
            if not student or not student.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: a registered and approved candidate profile is required",
                )
        return current_user

    return dependency


def get_user_permissions(db: Session, user: User) -> list[str]:
    if not user.role:
        return []
    rows = (
        db.query(Permission.permission_name)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .filter(RolePermission.role_id == user.role_id)
        .all()
    )
    return sorted({r[0] for r in rows})


def require_permissions(*required_perms: str) -> Callable:
    def dependency(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        role_name = current_user.role.name if current_user.role else None
        if role_name == "SUPER_ADMIN":
            return current_user
        user_perms = set(get_user_permissions(db, current_user))
        if not any(perm in user_perms for perm in required_perms):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role permissions for this resource",
            )
        return current_user

    return dependency


def get_assigned_exam_ids(db: Session, user: User) -> list[int]:
    rows = (
        db.query(ExamExaminerAssignment.exam_id)
        .filter(ExamExaminerAssignment.user_id == user.id)
        .all()
    )
    return [r[0] for r in rows]
