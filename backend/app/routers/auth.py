from datetime import timedelta
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.database.session import get_db, utc_now
from app.models.auth import Role, User, UserSession
from app.models.recruitment import College, Student
from app.schemas.common import (
    FirebaseLoginRequest,
    GoogleStudentRegistrationRequest,
    LoginRequest,
    RefreshRequest,
    StudentSelfRegister,
    TokenResponse,
    UserSummary,
)
from app.security.dependencies import bearer_scheme, get_current_user, get_user_permissions
from app.security.firebase_tokens import verify_firebase_id_token
from app.security.jwt_handler import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_token,
    new_session_jti,
)
from app.security.password import hash_password, verify_password
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
settings = get_settings()


def _create_login_session(
    user: User,
    request: Request,
    db: Session,
    portal: str | None = None,
) -> TokenResponse:
    if not user.is_active or user.account_status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive or pending administrator approval",
        )

    role_name = user.role.name if user.role else "STUDENT"
    # Portal checks only apply to email/password login (portal is always None for Google login)
    if portal == "ADMIN" and role_name == "STUDENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: candidate accounts must sign in using the Student Login tab",
        )
    if portal == "STUDENT" and role_name != "STUDENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: staff/admin accounts must sign in using the Admin Login tab",
        )

    if role_name == "STUDENT":
        student = db.query(Student).filter(Student.user_id == user.id).first()
        if not student:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: a registered and approved candidate profile is required",
            )
        if not student.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Your registration is pending administrator approval. "
                    "You will be notified once your account is activated."
                ),
            )

        db.query(UserSession).filter(
            UserSession.user_id == user.id,
            UserSession.is_active == True,
        ).update({"is_active": False, "revoked_at": utc_now()})

    jti = new_session_jti()
    access_token = create_access_token(user.id, role_name, jti)
    refresh_token = create_refresh_token(user.id, role_name, jti)
    db.add(
        UserSession(
            user_id=user.id,
            session_jti=jti,
            refresh_token_hash=hash_token(refresh_token),
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            is_active=True,
            expires_at=utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    user.last_login_at = utc_now()
    record_audit_log(
        db,
        user_id=user.id,
        action="LOGIN",
        entity_type="User",
        entity_id=str(user.id),
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserSummary(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=role_name,
            account_status=user.account_status,
            permissions=get_user_permissions(db, user),
            employee_code=user.employee_code,
            department=user.department,
        ),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    return _create_login_session(user, request, db, portal=payload.portal)


@router.post("/firebase")
def firebase_login(
    payload: FirebaseLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    claims = verify_firebase_id_token(
        payload.id_token,
        payload.google_access_token.get_secret_value()
        if payload.google_access_token
        else None,
    )
    email = claims.get("email")
    if not isinstance(email, str) or not email.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase account does not contain a valid email",
        )

    user = db.query(User).filter(User.email == email.lower().strip()).first()
    if not user:
        if payload.portal == "STUDENT":
            return {
                "registration_required": True,
                "email": email.lower().strip(),
            }
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Firebase account is not associated with a Diaspark user",
        )
    return _create_login_session(user, request, db, portal=payload.portal)


def _next_student_code(db: Session) -> str:
    year = utc_now().year
    prefix = f"STU-{year}-"
    existing = {
        code
        for (code,) in db.query(Student.student_code)
        .filter(Student.student_code.like(f"{prefix}%"))
        .all()
    }
    seq = 1
    for code in existing:
        try:
            seq = max(seq, int(code.rsplit("-", 1)[1]) + 1)
        except ValueError:
            continue
    candidate = f"{prefix}{seq:04d}"
    while candidate in existing:
        seq += 1
        candidate = f"{prefix}{seq:04d}"
    return candidate


@router.get("/colleges")
def list_registration_colleges(db: Session = Depends(get_db)):
    rows = db.query(College).filter(College.is_active == True).order_by(College.name.asc()).all()
    return [{"id": c.id, "name": c.name, "code": c.code} for c in rows]


@router.post("/register", response_model=TokenResponse, status_code=201)
def register_student(payload: StudentSelfRegister, request: Request, db: Session = Depends(get_db)):
    """Public student self-registration is disabled under strict Admin-controlled RBAC."""
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Public student registration is disabled. Only Diaspark administrators can create and approve candidate accounts.",
    )


@router.post("/google-register", status_code=201)
def register_google_student(
    payload: GoogleStudentRegistrationRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    claims = verify_firebase_id_token(
        payload.id_token,
        payload.google_access_token.get_secret_value()
        if payload.google_access_token
        else None,
    )
    firebase_claims = claims.get("firebase")
    email = claims.get("email")
    if (
        not isinstance(email, str)
        or not email.strip()
        or claims.get("email_verified") is not True
        or not isinstance(firebase_claims, dict)
        or firebase_claims.get("sign_in_provider") != "google.com"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Use a verified Google account to register as a candidate",
        )

    normalized_email = email.lower().strip()
    if db.query(User.id).filter(User.email == normalized_email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email already has a Diaspark account. Sign in or contact Admin.",
        )

    college = (
        db.query(College)
        .filter(College.id == payload.college_id, College.is_active == True)
        .first()
    )
    if not college:
        raise HTTPException(status_code=400, detail="Choose an active college")

    student_role = db.query(Role).filter(Role.name == "STUDENT").first()
    if not student_role:
        raise HTTPException(status_code=500, detail="STUDENT role missing")

    try:
        user = User(
            role_id=student_role.id,
            full_name=payload.full_name.strip(),
            email=normalized_email,
            mobile=payload.mobile_number.strip(),
            password_hash=hash_password(secrets.token_urlsafe(48)),
            account_status="PENDING_APPROVAL",
            is_active=False,
        )
        db.add(user)
        db.flush()

        student = Student(
            user_id=user.id,
            college_id=college.id,
            student_code=_next_student_code(db),
            registration_number=payload.registration_number.strip(),
            full_name=payload.full_name.strip(),
            email=normalized_email,
            mobile_number=payload.mobile_number.strip(),
            branch=payload.branch.strip(),
            academic_year=payload.academic_year.strip(),
            graduation_year=payload.graduation_year,
            cgpa=payload.cgpa,
            semester=payload.semester.strip(),
            marks_10th=payload.marks_10th,
            marks_12th=payload.marks_12th,
            is_active=False,
        )
        db.add(student)
        db.flush()
        record_audit_log(
            db,
            user_id=user.id,
            action="GOOGLE_CANDIDATE_REGISTRATION_SUBMITTED",
            entity_type="Student",
            entity_id=str(student.id),
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email or registration number is already registered",
        ) from exc

    return {
        "status": "PENDING_APPROVAL",
        "student_code": student.student_code,
        "message": "Your candidate details were submitted. Admin approval and exam assignment are required before access.",
    }


@router.post("/refresh")
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)):
    decoded = decode_token(payload.refresh_token, expected_type="refresh")
    jti = decoded.get("jti")
    subject = decoded.get("sub")
    try:
        user_id = int(subject)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        ) from exc
    sess = (
        db.query(UserSession)
        .filter(
            UserSession.session_jti == jti,
            UserSession.is_active == True,
            UserSession.expires_at > utc_now(),
        )
        .first()
    )
    if not sess or sess.refresh_token_hash != hash_token(payload.refresh_token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    if sess.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    user = db.query(User).filter(User.id == sess.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive user")

    role_name = user.role.name if user.role else "STUDENT"
    new_jti = new_session_jti()
    new_access = create_access_token(user.id, role_name, new_jti)
    new_refresh = create_refresh_token(user.id, role_name, new_jti)

    sess.session_jti = new_jti
    sess.refresh_token_hash = hash_token(new_refresh)
    sess.expires_at = utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    db.commit()

    return {
        "access_token": new_access,
        "refresh_token": new_refresh,
        "token_type": "bearer",
    }


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials:
        decoded = decode_token(credentials.credentials, expected_type="access")
        jti = decoded.get("jti")
        db.query(UserSession).filter(
            UserSession.user_id == current_user.id,
            UserSession.session_jti == jti,
        ).update({"is_active": False, "revoked_at": utc_now()})
        record_audit_log(
            db,
            user_id=current_user.id,
            action="LOGOUT",
            entity_type="User",
            entity_id=str(current_user.id),
        )
        db.commit()
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserSummary)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return UserSummary(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        role=current_user.role.name if current_user.role else "STUDENT",
        account_status=current_user.account_status,
        permissions=get_user_permissions(db, current_user),
        employee_code=current_user.employee_code,
        department=current_user.department,
    )
