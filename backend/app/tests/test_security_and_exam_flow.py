import os
import tempfile
import uuid
from datetime import timedelta
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, true
from sqlalchemy.dialects import mssql
from sqlalchemy.orm import sessionmaker

# Configure isolated SQLite test database before importing app modules
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["AUTO_SEED_ON_STARTUP"] = "false"
TEST_DEMO_PASSWORD = "test-only-seed-password"
CREATED_ADMIN_PASSWORD = "test-created-admin-password"
os.environ["DEMO_SEED_PASSWORD"] = TEST_DEMO_PASSWORD

from app.database.session import Base, get_db, utc_now  # noqa: E402
from app.database.seed import seed_database  # noqa: E402
from app.models.examination import (  # noqa: E402
    ExamPaperVersion,
    ExamPaperAnswerKey,
    Examination,
    ExaminationCategory,
    ExaminationResult,
    Question,
    StudentExaminationAssignment,
    StudentExaminationAttempt,
)
from app.models.recruitment import College, Student  # noqa: E402
from app.models.auth import User  # noqa: E402
from app.models.security import ExaminationSecuritySettings  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import (  # noqa: E402
    auth as auth_router,
    exams as exams_router,
    questions as questions_router,
    student_exams as student_exams_router,
)
from app.services import exam_papers  # noqa: E402

engine = create_engine(f"sqlite:///{_tmp_db.name}", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def test_paper_version_boolean_filter_compiles_for_sql_server():
    statement = select(ExamPaperVersion.id).where(
        ExamPaperVersion.is_current == true()
    )

    compiled = str(statement.compile(dialect=mssql.dialect()))

    assert "examination_paper_versions.is_current = 1" in compiled
    assert "examination_paper_versions.is_current IS 1" not in compiled


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)


@pytest.fixture(autouse=True)
def mock_firebase_id_token_verification(monkeypatch):
    def verify_test_token(token: str, google_access_token: str | None = None):
        unverified_prefix = "test-unverified-google-token:"
        if token.startswith(unverified_prefix):
            return {
                "email": token[len(unverified_prefix):],
                "email_verified": False,
                "firebase": {"sign_in_provider": "google.com"},
            }
        other_provider_prefix = "test-other-provider-token:"
        if token.startswith(other_provider_prefix):
            return {
                "email": token[len(other_provider_prefix):],
                "email_verified": True,
                "firebase": {"sign_in_provider": "password"},
            }
        google_prefix = "test-google-id-token:"
        if token.startswith(google_prefix):
            return {
                "email": token[len(google_prefix):],
                "email_verified": True,
                "firebase": {"sign_in_provider": "google.com"},
            }
        prefix = "test-id-token:"
        if not token.startswith(prefix):
            raise ValueError("Invalid test token")
        return {
            "email": token[len(prefix):],
            "email_verified": True,
            "firebase": {"sign_in_provider": "google.com"},
        }

    monkeypatch.setattr(auth_router, "verify_firebase_id_token", verify_test_token)


def _login(email: str) -> str:
    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": {
            "candidate1@example.com": TEST_DEMO_PASSWORD,
            "candidate2@example.com": TEST_DEMO_PASSWORD,
            "hr@example.com": TEST_DEMO_PASSWORD,
        }[email]},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_email_password_login_uses_sql_user_and_supports_case_insensitive_email():
    response = client.post(
        "/api/auth/login",
        json={"email": "HR@example.com", "password": TEST_DEMO_PASSWORD},
    )

    assert response.status_code == 200
    assert response.json()["user"]["role"] == "HR_ADMIN"


def test_created_admin_can_login_with_credentials_set_in_admin_management():
    super_admin_response = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": TEST_DEMO_PASSWORD, "portal": "ADMIN"},
    )
    assert super_admin_response.status_code == 200, super_admin_response.text
    headers = {"Authorization": f"Bearer {super_admin_response.json()['access_token']}"}

    created = client.post(
        "/api/admin/employees",
        json={
            "full_name": "Created Admin",
            "email": "created.admin@example.com",
            "role": "HR_ADMIN",
            "account_status": "ACTIVE",
            "password": CREATED_ADMIN_PASSWORD,
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    assert "password" not in created.json()

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "CREATED.ADMIN@EXAMPLE.COM",
            "password": CREATED_ADMIN_PASSWORD,
            "portal": "ADMIN",
        },
    )
    assert login_response.status_code == 200, login_response.text
    assert login_response.json()["user"]["role"] == "HR_ADMIN"

    wrong_password_response = client.post(
        "/api/auth/login",
        json={
            "email": "created.admin@example.com",
            "password": "WrongPassword@123",
            "portal": "ADMIN",
        },
    )
    assert wrong_password_response.status_code == 401


def test_email_password_login_rejects_wrong_password():
    response = client.post(
        "/api/auth/login",
        json={"email": "hr@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_student_excel_import_requires_a_password_per_candidate():
    import pandas as pd
    from io import BytesIO

    password = "bulk-import-test-password"
    workbook = BytesIO()
    pd.DataFrame(
        [
            {
                "full_name": "Candidate Missing Password",
                "email": "candidate-missing-password@example.com",
                "mobile_number": "0000000013",
                "college_code": "SGSITS",
                "registration_number": "DEMO-IMPORT-001",
                "password": None,
            },
            {
                "full_name": "Candidate With Password",
                "email": "candidate-with-password@example.com",
                "mobile_number": "0000000014",
                "college_code": "SGSITS",
                "registration_number": "DEMO-IMPORT-002",
                "password": password,
            },
        ]
    ).to_excel(workbook, index=False)

    response = client.post(
        "/api/students/import-excel",
        files={
            "file": (
                "candidates.xlsx",
                workbook.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        headers={"Authorization": f"Bearer {_login('hr@example.com')}"},
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"created_count": 1, "skipped_count": 1}
    missing_password_login = client.post(
        "/api/auth/login",
        json={
            "email": "candidate-missing-password@example.com",
            "password": TEST_DEMO_PASSWORD,
        },
    )
    assert missing_password_login.status_code == 401
    imported_candidate_login = client.post(
        "/api/auth/login",
        json={
            "email": "candidate-with-password@example.com",
            "password": password,
        },
    )
    assert imported_candidate_login.status_code == 200


def test_firebase_login_requires_matching_sql_user():
    response = client.post(
        "/api/auth/firebase",
        json={"id_token": "test-id-token:unknown@example.com"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Firebase account is not associated with a Diaspark user"


def test_unknown_google_student_is_sent_to_registration_without_app_session():
    response = client.post(
        "/api/auth/firebase",
        json={
            "id_token": "test-id-token:new.candidate@example.com",
            "portal": "STUDENT",
        },
    )

    assert response.status_code == 200
    assert response.json()["registration_required"] is True
    assert response.json()["email"] == "new.candidate@example.com"
    assert "access_token" not in response.json()

    admin_portal_response = client.post(
        "/api/auth/firebase",
        json={
            "id_token": "test-id-token:unknown.admin@example.com",
            "portal": "ADMIN",
        },
    )
    assert admin_portal_response.status_code == 403


def test_firebase_login_uses_matching_sql_user():
    response = client.post(
        "/api/auth/firebase",
        json={"id_token": "test-id-token:hr@example.com"},
    )

    assert response.status_code == 200
    assert response.json()["user"]["role"] == "HR_ADMIN"


def test_google_candidate_registration_waits_for_admin_approval():
    db = TestingSessionLocal()
    try:
        college = db.query(College).filter(College.code == "SGSITS").one()
        college_id = college.id
    finally:
        db.close()

    email = "google.candidate@example.com"
    payload = {
        "id_token": f"test-google-id-token:{email}",
        "full_name": "Google Candidate",
        "mobile_number": "9876543210",
        "college_id": college_id,
        "branch": "Computer Science",
        "academic_year": "Final Year",
        "graduation_year": 2027,
        "registration_number": "GOOGLE-REG-TEST-1",
        "cgpa": 8.25,
        "semester": "7th",
        "marks_10th": 90,
        "marks_12th": 88,
    }
    unverified = client.post(
        "/api/auth/google-register",
        json={**payload, "id_token": "test-unverified-google-token:unverified@example.com"},
    )
    assert unverified.status_code == 403
    non_google = client.post(
        "/api/auth/google-register",
        json={**payload, "id_token": "test-other-provider-token:other@example.com"},
    )
    assert non_google.status_code == 403

    registration = client.post("/api/auth/google-register", json=payload)

    assert registration.status_code == 201, registration.text
    assert registration.json()["status"] == "PENDING_APPROVAL"
    assert registration.json()["student_code"]

    denied_login = client.post(
        "/api/auth/firebase",
        json={"id_token": f"test-id-token:{email}", "portal": "STUDENT"},
    )
    assert denied_login.status_code == 403
    assert "pending administrator approval" in denied_login.json()["detail"].lower()

    admin_headers = {"Authorization": f"Bearer {_login('hr@example.com')}"}
    pending_candidates = client.get("/api/students", headers=admin_headers)
    assert pending_candidates.status_code == 200
    candidate = next(row for row in pending_candidates.json() if row["email"] == email)
    assert candidate["account_status"] == "PENDING_APPROVAL"
    assert candidate["is_active"] is False
    assert candidate["assigned_exam_ids"] == []

    approval = client.put(
        f"/api/students/{candidate['id']}",
        json={"account_status": "ACTIVE"},
        headers=admin_headers,
    )
    assert approval.status_code == 200
    approved_login = client.post(
        "/api/auth/firebase",
        json={"id_token": f"test-id-token:{email}", "portal": "STUDENT"},
    )
    assert approved_login.status_code == 200
    student_headers = {
        "Authorization": f"Bearer {approved_login.json()['access_token']}"
    }
    assert client.get("/api/student/exams", headers=student_headers).json() == []
    assert client.get("/api/admin/analytics/dashboard", headers=student_headers).status_code == 403

    db = TestingSessionLocal()
    try:
        exam_id = db.query(Examination.id).first()[0]
    finally:
        db.close()
    assignment = client.post(
        f"/api/exams/{exam_id}/assign-students",
        json={"student_ids": [candidate["id"]]},
        headers=admin_headers,
    )
    assert assignment.status_code == 200
    updated_candidates = client.get("/api/students", headers=admin_headers)
    updated_candidate = next(row for row in updated_candidates.json() if row["email"] == email)
    assert updated_candidate["assigned_exam_ids"] == [exam_id]


def test_completed_exam_can_be_deleted_from_application_without_deleting_data():
    now = student_exams_router._exam_schedule_now()
    db = TestingSessionLocal()
    try:
        source_exam = db.query(Examination).first()
        student = db.query(Student).filter(Student.email == "candidate2@example.com").one()
        admin = db.query(User).filter(User.email == "hr@example.com").one()
        exam = Examination(
            drive_id=source_exam.drive_id,
            title="Completed exam archive test",
            exam_code="COMPLETED-EXAM-ARCHIVE-TEST",
            duration_minutes=30,
            total_questions=1,
            total_marks=Decimal("1.00"),
            passing_marks=Decimal("1.00"),
            start_window=now - timedelta(hours=2),
            end_window=now - timedelta(hours=1),
            status="PUBLISHED",
            is_published=True,
            created_by=admin.id,
        )
        db.add(exam)
        db.flush()
        assignment = StudentExaminationAssignment(
            exam_id=exam.id,
            student_id=student.id,
            assigned_by=admin.id,
            status="IN_PROGRESS",
        )
        db.add(assignment)
        db.flush()
        attempt = StudentExaminationAttempt(
            assignment_id=assignment.id,
            exam_id=exam.id,
            student_id=student.id,
            attempt_number=1,
            status="IN_PROGRESS",
            must_submit_at=now + timedelta(minutes=30),
        )
        db.add(attempt)
        db.commit()
        exam_id = exam.id
        assignment_id = assignment.id
        attempt_id = attempt.id
    finally:
        db.close()

    admin_headers = {"Authorization": f"Bearer {_login('hr@example.com')}"}
    blocked = client.post(f"/api/exams/{exam_id}/archive", headers=admin_headers)
    assert blocked.status_code == 409
    assert "attempt in progress" in blocked.json()["detail"].lower()

    db = TestingSessionLocal()
    try:
        db.query(StudentExaminationAttempt).filter(
            StudentExaminationAttempt.id == attempt_id
        ).one().status = "SUBMITTED"
        db.commit()
    finally:
        db.close()

    archived = client.post(f"/api/exams/{exam_id}/archive", headers=admin_headers)
    assert archived.status_code == 200
    active_exams = client.get("/api/exams", headers=admin_headers)
    assert exam_id not in {exam["id"] for exam in active_exams.json()}
    deleted_exams = client.get(
        "/api/exams?include_archived=true",
        headers=admin_headers,
    )
    assert any(
        exam["id"] == exam_id and exam["status"] == "ARCHIVED"
        for exam in deleted_exams.json()
    )

    db = TestingSessionLocal()
    try:
        assert db.query(Examination).filter(Examination.id == exam_id).one().status == "ARCHIVED"
        assert db.query(StudentExaminationAssignment).filter(
            StudentExaminationAssignment.id == assignment_id
        ).count() == 1
        assert db.query(StudentExaminationAttempt).filter(
            StudentExaminationAttempt.id == attempt_id
        ).count() == 1
    finally:
        db.close()

    restored = client.post(f"/api/exams/{exam_id}/restore", headers=admin_headers)
    assert restored.status_code == 200
    restored_exam = next(
        exam for exam in client.get("/api/exams", headers=admin_headers).json()
        if exam["id"] == exam_id
    )
    assert restored_exam["status"] == "PUBLISHED"


def test_student_cannot_access_admin_results_or_excel():
    student_token = _login("candidate1@example.com")
    headers = {"Authorization": f"Bearer {student_token}"}

    assert client.get("/api/admin/results", headers=headers).status_code == 403
    assert client.get("/api/admin/results/export-excel", headers=headers).status_code == 403
    assert client.get("/api/questions", headers=headers).status_code == 403
    assert client.get("/api/admin/audit-logs", headers=headers).status_code == 403


def test_admin_analytics_includes_daily_recruitment_trend():
    admin_token = _login("hr@example.com")
    response = client.get(
        "/api/admin/analytics/dashboard",
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    assert response.status_code == 200
    trend = response.json()["charts"]["recruitment_trend"]
    assert len(trend) == 30

    latest_day = max(trend, key=lambda item: item["date"])
    assert latest_day["registrations"] == 2
    assert latest_day["exam_assignments"] == 2


def test_student_exam_flow_hides_answer_keys_and_marks(tmp_path, monkeypatch, request):
    student_token = _login("candidate1@example.com")
    headers = {"Authorization": f"Bearer {student_token}"}

    exams_res = client.get("/api/student/exams", headers=headers)
    assert exams_res.status_code == 200
    exams = exams_res.json()
    assert len(exams) >= 1
    exam_id = exams[0]["exam_id"]

    monkeypatch.setattr(exam_papers, "EXAM_PAPER_UPLOAD_DIR", tmp_path)
    db = TestingSessionLocal()
    try:
        exam = db.query(Examination).filter(Examination.id == int(exam_id)).one()
        original_paper_name = exam.paper_file_name
        original_paper_path = exam.paper_file_path
        original_start_window = exam.start_window
        original_end_window = exam.end_window
        schedule_now = student_exams_router._exam_schedule_now()
        exam.start_window = schedule_now + timedelta(minutes=10)
        exam.end_window = schedule_now + timedelta(minutes=40)
        db.commit()
    finally:
        db.close()

    def restore_exam_paper():
        db = TestingSessionLocal()
        try:
            exam = db.query(Examination).filter(Examination.id == int(exam_id)).one()
            exam.paper_file_name = original_paper_name
            exam.paper_file_path = original_paper_path
            exam.start_window = original_start_window
            exam.end_window = original_end_window
            db.commit()
        finally:
            db.close()

    request.addfinalizer(restore_exam_paper)

    hr_headers = {"Authorization": f"Bearer {_login('hr@example.com')}"}
    paper_content = b"PK\x03\x04student exam workbook"
    paper_upload = client.post(
        f"/api/exams/{exam_id}/paper",
        headers=hr_headers,
        files={
            "file": (
                "student-paper.xlsx",
                paper_content,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert paper_upload.status_code == 201
    updated_exams = client.get("/api/student/exams", headers=headers).json()
    not_yet_available = next(item for item in updated_exams if item["exam_id"] == exam_id)
    assert not_yet_available["status"] == "ASSIGNED"
    assert not_yet_available["can_start"] is False

    early_start_res = client.post(
        f"/api/student/exams/{exam_id}/start",
        json={"consent_given": True, "is_mobile": False},
        headers=headers,
    )
    assert early_start_res.status_code == 403

    db = TestingSessionLocal()
    try:
        exam = db.query(Examination).filter(Examination.id == int(exam_id)).one()
        exam.start_window = schedule_now - timedelta(minutes=1)
        exam.end_window = schedule_now + timedelta(minutes=30)
        db.commit()
    finally:
        db.close()

    updated_exams = client.get("/api/student/exams", headers=headers).json()
    available_exam = next(item for item in updated_exams if item["exam_id"] == exam_id)
    assert available_exam["paper_available"] is True
    assert available_exam["status"] == "AVAILABLE"

    unassigned_res = client.post(
        f"/api/student/exams/{uuid.uuid4()}/start",
        json={"consent_given": True, "is_mobile": False},
        headers=headers,
    )
    assert unassigned_res.status_code == 403

    no_consent_res = client.post(
        f"/api/student/exams/{exam_id}/start",
        json={"consent_given": False, "is_mobile": False},
        headers=headers,
    )
    assert no_consent_res.status_code == 403

    start_res = client.post(
        f"/api/student/exams/{exam_id}/start",
        json={"consent_given": True, "is_mobile": False},
        headers=headers,
    )
    assert start_res.status_code == 200
    attempt_id = start_res.json()["attempt_id"]
    attempt_headers = {
        **headers,
        "X-Exam-Session-Token": start_res.json()["exam_session_token"],
    }

    paper_url = f"/api/student/attempts/{attempt_id}/paper"
    assert client.get(paper_url, headers=headers).status_code == 403
    assert client.get(
        paper_url,
        headers={
            "Authorization": f"Bearer {_login('candidate2@example.com')}",
            "X-Exam-Session-Token": start_res.json()["exam_session_token"],
        },
    ).status_code == 404
    assert client.get(paper_url, headers=hr_headers).status_code == 403
    student_paper = client.get(paper_url, headers=attempt_headers)
    assert student_paper.status_code == 200
    assert student_paper.content == paper_content
    assert student_paper.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    assert client.get(
        f"/api/student/attempts/{attempt_id}/questions",
        headers=headers,
    ).status_code == 403

    other_student_token = _login("candidate2@example.com")
    assert client.get(
        f"/api/student/attempts/{attempt_id}/questions",
        headers={
            "Authorization": f"Bearer {other_student_token}",
            "X-Exam-Session-Token": start_res.json()["exam_session_token"],
        },
    ).status_code == 404

    q_res = client.get(f"/api/student/attempts/{attempt_id}/questions", headers=attempt_headers)
    assert q_res.status_code == 200
    questions = q_res.json()["questions"]
    assert len(questions) == 6

    # Verify zero answer-key leakage
    for q in questions:
        for opt in q["options"]:
            assert "is_correct" not in opt

    # Save first answer
    first_q = questions[0]
    save_res = client.post(
        f"/api/student/attempts/{attempt_id}/answers",
        json={
            "attempt_question_id": first_q["attempt_question_id"],
            "selected_option_id": first_q["options"][0]["option_id"],
            "is_marked_for_review": False,
        },
        headers=attempt_headers,
    )
    assert save_res.status_code == 200

    # Submit exam and confirm no marks or pass/fail exposed
    sub_res = client.post(
        f"/api/student/attempts/{attempt_id}/submit",
        json={"submission_type": "MANUAL"},
        headers=attempt_headers,
    )
    assert sub_res.status_code == 200
    body = sub_res.json()
    assert "Diaspark Hiring" in body["message"]
    assert "obtained_marks" not in body
    assert "pass_fail_status" not in body
    assert client.get(paper_url, headers=attempt_headers).status_code == 403

    # HR can review results & export 6-sheet Excel
    hr_token = _login("hr@example.com")
    hr_headers = {"Authorization": f"Bearer {hr_token}"}
    results_res = client.get("/api/admin/results", headers=hr_headers)
    assert results_res.status_code == 200
    assert len(results_res.json()) >= 1

    excel_res = client.get("/api/admin/results/export-excel", headers=hr_headers)
    assert excel_res.status_code == 200
    assert excel_res.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    db = TestingSessionLocal()
    try:
        result = db.query(ExaminationResult).filter(
            ExaminationResult.attempt_id == int(attempt_id)
        ).one()
        result.percentage = Decimal("-25.00")
        db.commit()
    finally:
        db.close()

    analytics_res = client.get("/api/admin/analytics/dashboard", headers=hr_headers)
    assert analytics_res.status_code == 200
    analytics = analytics_res.json()
    assert analytics["kpis"]["average_percentage"] == 0
    assert all(
        chart["avg_percentage"] >= 0
        for chart in analytics["charts"]["college_performance"]
    )


def test_student_profile_changes_require_admin_approval_before_exam_start():
    student_token = _login("candidate2@example.com")
    student_headers = {"Authorization": f"Bearer {student_token}"}
    profile_response = client.get("/api/student/profile", headers=student_headers)

    assert profile_response.status_code == 200
    original_profile = profile_response.json()
    assert original_profile["profile_complete"] is True
    assert original_profile["student_code"] == "STU-2026-002"
    assert original_profile["semester"]
    assert original_profile["marks_10th"] is not None
    assert original_profile["marks_12th"] is not None

    payload = {
        "full_name": "Priya Patel Updated",
        "mobile_number": original_profile["mobile_number"],
        "college_id": original_profile["college_id"],
        "registration_number": original_profile["registration_number"],
        "branch": original_profile["branch"],
        "academic_year": original_profile["academic_year"],
        "graduation_year": original_profile["graduation_year"],
        "cgpa": original_profile["cgpa"],
        "semester": original_profile["semester"],
        "marks_10th": original_profile["marks_10th"],
        "marks_12th": original_profile["marks_12th"],
    }
    request_response = client.post(
        "/api/student/profile/change-requests",
        json=payload,
        headers=student_headers,
    )
    assert request_response.status_code == 201
    assert request_response.json()["status"] == "PENDING"
    assert client.post(
        "/api/student/profile/change-requests",
        json=payload,
        headers=student_headers,
    ).status_code == 409

    exams = client.get("/api/student/exams", headers=student_headers).json()
    exam_id = exams[0]["exam_id"]
    assert exams[0]["profile_review_pending"] is True
    denied_start = client.post(
        f"/api/student/exams/{exam_id}/start",
        json={"consent_given": True, "is_mobile": False},
        headers=student_headers,
    )
    assert denied_start.status_code == 403
    assert "pending administrator approval" in denied_start.json()["detail"]

    admin_headers = {"Authorization": f"Bearer {_login('hr@example.com')}"}
    pending = client.get(
        "/api/students/profile-change-requests/pending",
        headers=admin_headers,
    )
    assert pending.status_code == 200
    change_request = next(
        request
        for request in pending.json()
        if request["student_code"] == original_profile["student_code"]
    )
    assert change_request["proposed_values"]["full_name"] == payload["full_name"]

    review_response = client.put(
        f"/api/students/profile-change-requests/{request_response.json()['request_id']}",
        json={"decision": "APPROVE", "review_note": "Verified candidate details"},
        headers=admin_headers,
    )
    assert review_response.status_code == 200
    updated_profile = client.get("/api/student/profile", headers=student_headers).json()
    assert updated_profile["full_name"] == payload["full_name"]
    assert updated_profile["email"] == original_profile["email"]
    assert updated_profile["student_code"] == original_profile["student_code"]
    assert updated_profile["semester"] == original_profile["semester"]
    assert updated_profile["marks_10th"] == original_profile["marks_10th"]
    assert updated_profile["marks_12th"] == original_profile["marks_12th"]

    rejected_payload = {**payload, "full_name": "Name Should Not Be Applied"}
    rejected_request = client.post(
        "/api/student/profile/change-requests",
        json=rejected_payload,
        headers=student_headers,
    )
    assert rejected_request.status_code == 201
    rejection = client.put(
        f"/api/students/profile-change-requests/{rejected_request.json()['request_id']}",
        json={"decision": "REJECT", "review_note": "Please verify your name"},
        headers=admin_headers,
    )
    assert rejection.status_code == 200
    unchanged_profile = client.get("/api/student/profile", headers=student_headers).json()
    assert unchanged_profile["full_name"] == payload["full_name"]
    assert unchanged_profile["latest_profile_change"]["status"] == "REJECTED"

    db = TestingSessionLocal()
    try:
        student = db.query(Student).filter(
            Student.student_code == original_profile["student_code"]
        ).one()
        student.full_name = original_profile["full_name"]
        user = db.query(User).filter(User.id == student.user_id).one()
        user.full_name = original_profile["full_name"]
        db.commit()
    finally:
        db.close()


def test_incomplete_student_profile_cannot_start_exam():
    student_token = _login("candidate2@example.com")
    student_headers = {"Authorization": f"Bearer {student_token}"}
    db = TestingSessionLocal()
    try:
        student = db.query(Student).filter(
            Student.email == "candidate2@example.com"
        ).one()
        original_marks_10th = student.marks_10th
        student.marks_10th = None
        db.commit()
        exam_id = client.get("/api/student/exams", headers=student_headers).json()[0]["exam_id"]
        profile = client.get("/api/student/profile", headers=student_headers).json()
        assert profile["profile_complete"] is False
        denied_start = client.post(
            f"/api/student/exams/{exam_id}/start",
            json={"consent_given": True, "is_mobile": False},
            headers=student_headers,
        )
        assert denied_start.status_code == 403
        assert "Complete all required candidate profile details" in denied_start.json()["detail"]
    finally:
        student = db.query(Student).filter(
            Student.email == "candidate2@example.com"
        ).one()
        student.marks_10th = original_marks_10th
        db.commit()
        db.close()


def test_candidate_must_submit_details_24_hours_before_exam_start():
    student_token = _login("candidate2@example.com")
    student_headers = {"Authorization": f"Bearer {student_token}"}
    exam = client.get("/api/student/exams", headers=student_headers).json()[0]
    db = TestingSessionLocal()
    try:
        student = db.query(Student).filter(
            Student.email == "candidate2@example.com"
        ).one()
        scheduled_exam = db.query(Examination).filter(
            Examination.id == int(exam["exam_id"])
        ).one()
        original_created_at = student.created_at
        deadline = scheduled_exam.start_window - timedelta(hours=24)
        student.created_at = deadline + timedelta(seconds=1)
        db.commit()

        late_submission = client.get("/api/student/exams", headers=student_headers).json()[0]
        assert late_submission["registration_eligible"] is False
        assert late_submission["can_start"] is False
        denied_start = client.post(
            f"/api/student/exams/{late_submission['exam_id']}/start",
            json={"consent_given": True, "is_mobile": False},
            headers=student_headers,
        )
        assert denied_start.status_code == 403
        assert "24 hours before the examination window opens" in denied_start.json()["detail"]

        student.created_at = deadline
        db.commit()
        on_time_submission = client.get("/api/student/exams", headers=student_headers).json()[0]
        assert on_time_submission["registration_eligible"] is True
    finally:
        student = db.query(Student).filter(
            Student.email == "candidate2@example.com"
        ).one()
        student.created_at = original_created_at
        db.commit()
        db.close()


def test_violation_threshold_ends_attempt_for_admin_review_and_allows_restore():
    login_response = client.post(
        "/api/auth/login",
        json={"email": "candidate2@example.com", "password": TEST_DEMO_PASSWORD},
    )
    assert login_response.status_code == 200
    headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

    exams_response = client.get("/api/student/exams", headers=headers)
    assert exams_response.status_code == 200
    exam_id = exams_response.json()[0]["exam_id"]

    start_response = client.post(
        f"/api/student/exams/{exam_id}/start",
        json={"consent_given": True, "is_mobile": False},
        headers=headers,
    )
    assert start_response.status_code == 200
    attempt_id = start_response.json()["attempt_id"]
    attempt_headers = {
        **headers,
        "X-Exam-Session-Token": start_response.json()["exam_session_token"],
    }

    db = TestingSessionLocal()
    try:
        exam = db.query(Examination).filter(Examination.id == int(exam_id)).one()
        original_end_window = exam.end_window
        exam.end_window = exam.start_window
        db.commit()
    finally:
        db.close()
    try:
        resumed_response = client.post(
            f"/api/student/exams/{exam_id}/start",
            json={"consent_given": True, "is_mobile": False},
            headers=attempt_headers,
        )
        assert resumed_response.status_code == 200
        assert resumed_response.json()["attempt_id"] == attempt_id
    finally:
        db = TestingSessionLocal()
        try:
            exam = db.query(Examination).filter(Examination.id == int(exam_id)).one()
            exam.end_window = original_end_window
            db.commit()
        finally:
            db.close()

    for violation_number in range(1, 4):
        event_id = str(uuid.uuid4())
        activity_response = client.post(
            f"/api/student/attempts/{attempt_id}/activity",
            json={
                "event_id": event_id,
                "event_type": "RESTRICTED_SHORTCUT_ATTEMPT",
                "severity": "INFO",
            },
            headers=attempt_headers,
        )
        assert activity_response.status_code == 200
        assert activity_response.json()["violation_count"] == violation_number
        if violation_number == 1:
            duplicate_response = client.post(
                f"/api/student/attempts/{attempt_id}/activity",
                json={
                    "event_id": event_id,
                    "event_type": "RESTRICTED_SHORTCUT_ATTEMPT",
                    "severity": "INFO",
                },
                headers=attempt_headers,
            )
            assert duplicate_response.status_code == 200
            assert duplicate_response.json()["violation_count"] == 1

    assert activity_response.json()["auto_submitted"] is True
    assert activity_response.json()["status"] == "UNDER_REVIEW"
    assert activity_response.json()["message"]
    duplicate_terminal_event = client.post(
        f"/api/student/attempts/{attempt_id}/activity",
        json={"event_id": event_id, "event_type": "RESTRICTED_SHORTCUT_ATTEMPT"},
        headers=attempt_headers,
    )
    assert duplicate_terminal_event.status_code == 200
    assert duplicate_terminal_event.json()["status"] == "UNDER_REVIEW"
    assert duplicate_terminal_event.json()["violation_count"] == 3
    questions_response = client.get(
        f"/api/student/attempts/{attempt_id}/questions",
        headers=attempt_headers,
    )
    assert questions_response.status_code == 403

    hr_token = _login("hr@example.com")
    review_response = client.put(
        f"/api/admin/security/attempts/{attempt_id}/review",
        json={"decision": "RESTORE", "review_note": "Reviewed event and restored access"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert review_response.status_code == 200

    exams_response = client.get("/api/student/exams", headers=headers)
    assert exams_response.status_code == 200
    assert exams_response.json()[0]["status"] == "AVAILABLE"

    next_start = client.post(
        f"/api/student/exams/{exam_id}/start",
        json={"consent_given": True, "is_mobile": False},
        headers=headers,
    )
    assert next_start.status_code == 200
    next_attempt_id = next_start.json()["attempt_id"]
    next_attempt_headers = {
        **headers,
        "X-Exam-Session-Token": next_start.json()["exam_session_token"],
    }
    tab_switch = client.post(
        f"/api/student/attempts/{next_attempt_id}/activity",
        json={"event_id": str(uuid.uuid4()), "event_type": "TAB_SWITCH"},
        headers=next_attempt_headers,
    )
    assert tab_switch.status_code == 200
    assert tab_switch.json()["terminated"] is True
    assert tab_switch.json()["status"] == "UNDER_REVIEW"

    tab_review = client.put(
        f"/api/admin/security/attempts/{next_attempt_id}/review",
        json={"decision": "RESTORE", "review_note": "Reviewed tab-switch incident"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert tab_review.status_code == 200
    blur_start = client.post(
        f"/api/student/exams/{exam_id}/start",
        json={"consent_given": True, "is_mobile": False},
        headers=headers,
    )
    assert blur_start.status_code == 200
    blur_attempt_headers = {
        **headers,
        "X-Exam-Session-Token": blur_start.json()["exam_session_token"],
    }
    window_blur = client.post(
        f"/api/student/attempts/{blur_start.json()['attempt_id']}/activity",
        json={"event_id": str(uuid.uuid4()), "event_type": "WINDOW_BLUR"},
        headers=blur_attempt_headers,
    )
    assert window_blur.status_code == 200
    assert window_blur.json()["terminated"] is True
    assert window_blur.json()["status"] == "UNDER_REVIEW"


@pytest.mark.parametrize("event_type", ["FULLSCREEN_EXIT", "SCREEN_CAPTURE_ATTEMPT"])
def test_fullscreen_exit_and_screenshot_attempt_end_exam_immediately(event_type):
    student_token = _login("candidate2@example.com")
    student_headers = {"Authorization": f"Bearer {student_token}"}
    exam_id = client.get("/api/student/exams", headers=student_headers).json()[0]["exam_id"]

    start = client.post(
        f"/api/student/exams/{exam_id}/start",
        json={"consent_given": True, "is_mobile": False},
        headers=student_headers,
    )
    assert start.status_code == 200, start.text
    attempt_headers = {
        **student_headers,
        "X-Exam-Session-Token": start.json()["exam_session_token"],
    }

    event_response = client.post(
        f"/api/student/attempts/{start.json()['attempt_id']}/activity",
        json={"event_id": str(uuid.uuid4()), "event_type": event_type},
        headers=attempt_headers,
    )
    assert event_response.status_code == 200, event_response.text
    assert event_response.json()["terminated"] is True
    assert event_response.json()["auto_submitted"] is True
    assert event_response.json()["status"] == "UNDER_REVIEW"

    admin_token = _login("hr@example.com")
    review_response = client.put(
        f"/api/admin/security/attempts/{start.json()['attempt_id']}/review",
        json={"decision": "RESTORE", "review_note": "Reviewed browser security event"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert review_response.status_code == 200, review_response.text


def test_inactive_student_cannot_log_in_or_use_existing_session():
    student_token = _login("candidate1@example.com")
    student_db = TestingSessionLocal()
    try:
        student = student_db.query(Student).filter(
            Student.email == "candidate1@example.com"
        ).one()
        student_id = student.id
        student.is_active = False
        student_db.commit()
    finally:
        student_db.close()

    try:
        denied_login = client.post(
            "/api/auth/login",
            json={"email": "candidate1@example.com", "password": TEST_DEMO_PASSWORD},
        )
        assert denied_login.status_code == 403
        denied_request = client.get(
            "/api/student/exams",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert denied_request.status_code == 403
        assert "Access denied" in denied_request.json()["detail"]
    finally:
        student_db = TestingSessionLocal()
        try:
            student = student_db.query(Student).filter(Student.id == student_id).one()
            student.is_active = True
            student_db.commit()
        finally:
            student_db.close()


def test_rbac_public_registration_disabled_and_portal_separation():
    reg_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Random User",
            "email": "random@gmail.com",
            "mobile_number": "9999999999",
            "password": "Password123!",
            "college_id": 1,
            "branch": "CS",
            "academic_year": "Final Year",
            "graduation_year": 2026,
            "registration_number": "RND-1",
        },
    )
    assert reg_res.status_code == 403

    # Student cannot log into ADMIN portal
    stu_wrong_portal = client.post(
        "/api/auth/login",
        json={"email": "candidate1@example.com", "password": TEST_DEMO_PASSWORD, "portal": "ADMIN"},
    )
    assert stu_wrong_portal.status_code == 403

    # Admin cannot log into STUDENT portal
    adm_wrong_portal = client.post(
        "/api/auth/login",
        json={"email": "hr@example.com", "password": TEST_DEMO_PASSWORD, "portal": "STUDENT"},
    )
    assert adm_wrong_portal.status_code == 403


def test_rbac_admin_vs_super_admin_vs_examiner_permissions():
    hr_token = _login("hr@example.com")
    hr_headers = {"Authorization": f"Bearer {hr_token}"}

    # Normal Admin cannot access Admin Management or create Super Admin
    assert client.get("/api/admin/employees", headers=hr_headers).status_code == 403
    assert client.post(
        "/api/admin/employees",
        json={"full_name": "Bad", "email": "bad@example.com", "role": "SUPER_ADMIN", "password": "Password@1"},
        headers=hr_headers,
    ).status_code == 403

    # Super Admin can create Examiner & Admin creates candidate with assigned exam
    sa_res = client.post("/api/auth/login", json={"email": "admin@example.com", "password": TEST_DEMO_PASSWORD})
    assert sa_res.status_code == 200
    sa_headers = {"Authorization": f"Bearer {sa_res.json()['access_token']}"}
    assert client.get("/api/admin/employees", headers=sa_headers).status_code == 200

    exams = client.get("/api/exams", headers=hr_headers).json()
    exam_id = exams[0]["id"]

    # Admin creates Candidate with custom Candidate ID, college name, and assigned exam
    cand_res = client.post(
        "/api/students",
        json={
            "full_name": "Karan Verma",
            "student_code": "CAND-RBAC-001",
            "email": "karan.verma@gmail.com",
            "mobile_number": "9826099988",
            "college_name": "Acropolis Institute",
            "branch": "Computer Science",
            "graduation_year": 2026,
            "account_status": "ACTIVE",
            "assigned_exam_id": exam_id,
            "password": "TempPass@123",
        },
        headers=hr_headers,
    )
    assert cand_res.status_code == 201, cand_res.text
    assert cand_res.json()["student_code"] == "CAND-RBAC-001"

    # Candidate logs into STUDENT portal and sees the assigned exam
    cand_login = client.post(
        "/api/auth/login",
        json={"email": "karan.verma@gmail.com", "password": "TempPass@123", "portal": "STUDENT"},
    )
    assert cand_login.status_code == 200
    cand_exams = client.get(
        "/api/student/exams",
        headers={"Authorization": f"Bearer {cand_login.json()['access_token']}"},
    )
    assert cand_exams.status_code == 200
    assert len(cand_exams.json()) == 1

    # Examiner permissions: assigned exams/questions/results & view-only proctoring, denied user/admin mgmt
    ex_login = client.post(
        "/api/auth/login",
        json={"email": "examiner@example.com", "password": TEST_DEMO_PASSWORD, "portal": "ADMIN"},
    )
    assert ex_login.status_code == 200
    ex_headers = {"Authorization": f"Bearer {ex_login.json()['access_token']}"}
    assert client.get("/api/students", headers=ex_headers).status_code == 403
    assert client.get("/api/admin/employees", headers=ex_headers).status_code == 403
    assert client.get("/api/exams", headers=ex_headers).status_code == 200
    assert client.get("/api/questions", headers=ex_headers).status_code == 200
    assert client.get(f"/api/admin/security/settings/{exam_id}", headers=ex_headers).status_code == 200
    assert client.put(
        f"/api/admin/security/settings/{exam_id}",
        json={"require_fullscreen": False, "max_tab_switch_violations": 3, "warning_threshold": 1},
        headers=ex_headers,
    ).status_code == 403


def test_admin_can_upload_and_download_exam_paper(tmp_path, monkeypatch):
    monkeypatch.setattr(exam_papers, "EXAM_PAPER_UPLOAD_DIR", tmp_path)
    headers = {"Authorization": f"Bearer {_login('hr@example.com')}"}
    db = TestingSessionLocal()
    try:
        source_exam = db.query(Examination).first()
        admin = db.query(User).filter(User.email == "hr@example.com").one()
        exam = Examination(
            drive_id=source_exam.drive_id,
            title="Paper upload access test",
            exam_code="PAPER-UPLOAD-ACCESS-TEST",
            description="Test paper upload access without a student attempt.",
            instructions="",
            duration_minutes=10,
            total_questions=1,
            total_marks=Decimal("1.00"),
            passing_marks=Decimal("1.00"),
            start_window=student_exams_router._exam_schedule_now(),
            end_window=student_exams_router._exam_schedule_now() + timedelta(minutes=10),
            status="DRAFT",
            is_published=False,
            created_by=admin.id,
        )
        db.add(exam)
        db.commit()
        exam_id = exam.id
    finally:
        db.close()

    upload = client.post(
        f"/api/exams/{exam_id}/paper",
        headers=headers,
        files={"file": ("assessment.pdf", b"%PDF-1.7\nexam paper", "application/pdf")},
    )
    assert upload.status_code == 201, upload.text
    assert upload.json()["file_name"] == "assessment.pdf"

    listed_exam = next(item for item in client.get("/api/exams", headers=headers).json() if item["id"] == exam_id)
    assert listed_exam["paper_file_name"] == "assessment.pdf"
    download = client.get(f"/api/exams/{exam_id}/paper", headers=headers)
    assert download.status_code == 200
    assert download.content == b"%PDF-1.7\nexam paper"

    excel_papers = [
        (
            "assessment.xlsx",
            b"PK\x03\x04spreadsheet workbook",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ),
        (
            "assessment.xls",
            bytes.fromhex("D0CF11E0A1B11AE1") + b"legacy spreadsheet workbook",
            "application/vnd.ms-excel",
        ),
    ]
    for filename, content, media_type in excel_papers:
        upload = client.post(
            f"/api/exams/{exam_id}/paper",
            headers=headers,
            files={"file": (filename, content, media_type)},
        )
        assert upload.status_code == 201, upload.text
        assert upload.json()["file_name"] == filename

        download = client.get(f"/api/exams/{exam_id}/paper", headers=headers)
        assert download.status_code == 200
        assert download.content == content
        assert download.headers["content-type"] == media_type

    db = TestingSessionLocal()
    try:
        versions = (
            db.query(ExamPaperVersion)
            .filter(ExamPaperVersion.exam_id == int(exam_id))
            .order_by(ExamPaperVersion.created_at)
            .all()
        )
        assert len(versions) == 3
        assert {version.file_name for version in versions} == {
            "assessment.pdf",
            "assessment.xlsx",
            "assessment.xls",
        }
        assert sum(version.is_current for version in versions) == 1
        assert next(version for version in versions if version.is_current).file_name == "assessment.xls"
        archived_paths = [tmp_path / version.stored_file_name for version in versions]
        assert all(path.is_file() for path in archived_paths)
    finally:
        db.close()

    removed = client.delete(f"/api/exams/{exam_id}/paper", headers=headers)
    assert removed.status_code == 200, removed.text
    assert removed.json()["archived"] is True
    assert all(path.is_file() for path in archived_paths)
    db = TestingSessionLocal()
    try:
        exam = db.query(Examination).filter(Examination.id == int(exam_id)).one()
        assert exam.paper_file_name is None
        assert exam.paper_file_path is None
        assert not any(
            version.is_current
            for version in db.query(ExamPaperVersion)
            .filter(ExamPaperVersion.exam_id == int(exam_id))
            .all()
        )
    finally:
        db.close()

    replacement_content = b"%PDF-1.7\nreplacement paper"
    replacement = client.post(
        f"/api/exams/{exam_id}/paper",
        headers=headers,
        files={"file": ("replacement.pdf", replacement_content, "application/pdf")},
    )
    assert replacement.status_code == 201, replacement.text
    assert all(path.is_file() for path in archived_paths)
    assert client.get(f"/api/exams/{exam_id}/paper", headers=headers).content == replacement_content
    db = TestingSessionLocal()
    try:
        versions = (
            db.query(ExamPaperVersion)
            .filter(ExamPaperVersion.exam_id == int(exam_id))
            .all()
        )
        assert sum(version.is_current for version in versions) == 1
        assert next(version for version in versions if version.is_current).file_name == "replacement.pdf"
    finally:
        db.close()
    listed_exam = next(item for item in client.get("/api/exams", headers=headers).json() if item["id"] == exam_id)
    assert listed_exam["paper_version_count"] == 4

    student_headers = {"Authorization": f"Bearer {_login('candidate1@example.com')}"}
    denied_download = client.get(f"/api/exams/{exam_id}/paper", headers=student_headers)
    assert denied_download.status_code == 403

    rejected = client.post(
        f"/api/exams/{exam_id}/paper",
        headers=headers,
        files={"file": ("assessment.exe", b"not a paper", "application/octet-stream")},
    )
    assert rejected.status_code == 400

    rejected_content = client.post(
        f"/api/exams/{exam_id}/paper",
        headers=headers,
        files={"file": ("assessment.pdf", b"not a PDF", "application/pdf")},
    )
    assert rejected_content.status_code == 400
    db = TestingSessionLocal()
    try:
        db.query(Examination).filter(Examination.id == int(exam_id)).delete()
        db.commit()
    finally:
        db.close()


def test_question_excel_import_rejects_unrecognized_paper_format(monkeypatch):
    monkeypatch.setattr(
        questions_router.pd,
        "read_excel",
        lambda *_args, **_kwargs: questions_router.pd.DataFrame({"Prompt": ["Example question"]}),
    )
    headers = {"Authorization": f"Bearer {_login('hr@example.com')}"}

    response = client.post(
        "/api/questions/import-excel",
        headers=headers,
        files={"file": ("paper.xlsx", b"test workbook", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )

    assert response.status_code == 400
    assert "missing required columns" in response.json()["detail"]
    assert "option_a" in response.json()["detail"]


def test_question_excel_import_accepts_question_bank_headers(monkeypatch):
    db = TestingSessionLocal()
    try:
        category = db.query(ExaminationCategory).first()
        assert category
        category_name = category.name
    finally:
        db.close()

    question_text = "Excel import regression question"
    workbook_rows = questions_router.pd.DataFrame(
        [
            {
                "Category": category_name,
                "Question": question_text,
                "Option A": "First answer",
                "Option B": "Second answer",
                "Option C": "Third answer",
                "Option D": "Fourth answer",
                "Correct Answer": "B",
            }
        ]
    )
    monkeypatch.setattr(questions_router.pd, "read_excel", lambda *_args, **_kwargs: workbook_rows)
    headers = {"Authorization": f"Bearer {_login('hr@example.com')}"}

    response = client.post(
        "/api/questions/import-excel",
        headers=headers,
        files={"file": ("questions.xlsx", b"test workbook", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )

    assert response.status_code == 200, response.text
    assert response.json()["created_count"] == 1
    db = TestingSessionLocal()
    try:
        question = db.query(Question).filter(Question.question_text == question_text).one()
        assert question.is_active
        assert [option.option_label for option in question.options if option.is_correct] == ["B"]
        db.delete(question)
        db.commit()
    finally:
        db.close()


def test_student_paper_exam_upload_answer_submission_and_result(tmp_path, monkeypatch):
    exam_now = student_exams_router._exam_schedule_now()
    db = TestingSessionLocal()
    try:
        student = db.query(Student).filter(Student.email == "candidate2@example.com").one()
        admin = db.query(User).filter(User.email == "hr@example.com").one()
        source_exam = db.query(Examination).first()
        exam = Examination(
            drive_id=source_exam.drive_id,
            title="Paper exam integration test",
            exam_code="PAPER-EXAM-INTEGRATION",
            description="Uploaded question paper with a separate answer key.",
            instructions="Answer using the A-D answer sheet.",
            duration_minutes=30,
            total_questions=50,
            total_marks=Decimal("50.00"),
            passing_marks=Decimal("25.00"),
            start_window=exam_now - timedelta(minutes=2),
            end_window=exam_now + timedelta(minutes=30),
            status="PUBLISHED",
            is_published=True,
            created_by=admin.id,
        )
        db.add(exam)
        db.flush()
        db.add(
            StudentExaminationAssignment(
                exam_id=exam.id,
                student_id=student.id,
                assigned_by=admin.id,
                status="ASSIGNED",
            )
        )
        db.add(ExaminationSecuritySettings(exam_id=exam.id))
        db.commit()
        exam_id = exam.id
    finally:
        db.close()

    monkeypatch.setattr(exam_papers, "EXAM_PAPER_UPLOAD_DIR", tmp_path)
    answer_key_rows = [
        {
            "question_number": question_number,
            "correct_option": "A",
            "marks": 1,
            "negative_marks": 0.5,
        }
        for question_number in range(1, 51)
    ]
    monkeypatch.setattr(
        exams_router.pd,
        "read_excel",
        lambda *_args, **_kwargs: exams_router.pd.DataFrame(answer_key_rows[:1]),
    )
    admin_headers = {"Authorization": f"Bearer {_login('hr@example.com')}"}
    paper = client.post(
        f"/api/exams/{exam_id}/paper",
        headers=admin_headers,
        files={"file": ("paper.png", b"\x89PNG\r\n\x1a\npaper image", "image/png")},
    )
    assert paper.status_code == 201, paper.text
    invalid_key = client.post(
        f"/api/exams/{exam_id}/paper-answer-key",
        headers=admin_headers,
        files={"file": ("answer-key.xlsx", b"workbook", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert invalid_key.status_code == 400
    assert "exactly 50 question rows" in invalid_key.json()["detail"]

    student_headers = {"Authorization": f"Bearer {_login('candidate2@example.com')}"}
    not_ready_exams = client.get("/api/student/exams", headers=student_headers).json()
    not_ready_exam = next(item for item in not_ready_exams if item["exam_id"] == exam_id)
    assert not_ready_exam["paper_setup_required"] is True
    assert not_ready_exam["can_start"] is False
    early_start = client.post(
        f"/api/student/exams/{exam_id}/start",
        headers=student_headers,
        json={"consent_given": True, "is_mobile": False},
    )
    assert early_start.status_code == 409
    assert "complete answer key" in early_start.json()["detail"]

    monkeypatch.setattr(
        exams_router.pd,
        "read_excel",
        lambda *_args, **_kwargs: exams_router.pd.DataFrame(answer_key_rows),
    )
    key = client.post(
        f"/api/exams/{exam_id}/paper-answer-key",
        headers=admin_headers,
        files={"file": ("answer-key.xlsx", b"workbook", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert key.status_code == 201, key.text
    assert key.json()["created_count"] == 50

    score_change = client.put(
        f"/api/exams/{exam_id}",
        headers=admin_headers,
        json={"total_questions": 49},
    )
    assert score_change.status_code == 409
    edit = client.put(
        f"/api/exams/{exam_id}",
        headers=admin_headers,
        json={
            "title": "Updated paper exam integration test",
            "duration_minutes": 35,
            "question_rules": [],
        },
    )
    assert edit.status_code == 200, edit.text

    student_exams = client.get("/api/student/exams", headers=student_headers).json()
    paper_exam = next(item for item in student_exams if item["exam_id"] == exam_id)
    assert paper_exam["paper_exam_mode"] is True
    assert paper_exam["paper_setup_required"] is False
    assert paper_exam["can_start"] is True

    started = client.post(
        f"/api/student/exams/{exam_id}/start",
        headers=student_headers,
        json={"consent_given": True, "is_mobile": False},
    )
    assert started.status_code == 200, started.text
    assert started.json()["paper_exam_mode"] is True
    attempt_id = started.json()["attempt_id"]
    locked_edit = client.put(
        f"/api/exams/{exam_id}",
        headers=admin_headers,
        json={"duration_minutes": 45},
    )
    assert locked_edit.status_code == 409
    session_headers = {
        **student_headers,
        "X-Exam-Session-Token": started.json()["exam_session_token"],
    }

    questions = client.get(
        f"/api/student/attempts/{attempt_id}/questions",
        headers=session_headers,
    )
    assert questions.status_code == 200
    assert questions.json()["paper_exam_mode"] is True
    assert len(questions.json()["paper_questions"]) == 50
    assert "correct_option" not in questions.json()["paper_questions"][0]
    paper_preview = client.get(
        f"/api/student/attempts/{attempt_id}/paper",
        headers=session_headers,
    )
    assert paper_preview.status_code == 200
    assert paper_preview.content.startswith(b"\x89PNG\r\n\x1a\n")
    premature_result = client.get(
        f"/api/student/attempts/{attempt_id}/paper-result",
        headers=student_headers,
    )
    assert premature_result.status_code == 403

    for question_number, selected_option in ((1, "A"), (2, "B")):
        saved = client.post(
            f"/api/student/attempts/{attempt_id}/paper-answers",
            headers=session_headers,
            json={"question_number": question_number, "selected_option": selected_option},
        )
        assert saved.status_code == 200, saved.text

    submitted = client.post(
        f"/api/student/attempts/{attempt_id}/submit",
        headers=session_headers,
        json={"submission_type": "MANUAL"},
    )
    assert submitted.status_code == 200
    result = client.get(
        f"/api/student/attempts/{attempt_id}/paper-result",
        headers=student_headers,
    )
    assert result.status_code == 403, result.text

    replacement_paper = client.post(
        f"/api/exams/{exam_id}/paper",
        headers=admin_headers,
        files={"file": ("replacement.png", b"\x89PNG\r\n\x1a\nreplacement", "image/png")},
    )
    assert replacement_paper.status_code == 409
    removed_paper = client.delete(f"/api/exams/{exam_id}/paper", headers=admin_headers)
    assert removed_paper.status_code == 409
    replacement_key = client.post(
        f"/api/exams/{exam_id}/paper-answer-key",
        headers=admin_headers,
        files={"file": ("replacement.xlsx", b"workbook", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert replacement_key.status_code == 409

    admin_review = client.get(
        f"/api/admin/results/{attempt_id}/answers",
        headers=admin_headers,
    )
    assert admin_review.status_code == 200, admin_review.text
    assert len(admin_review.json()["questions"]) == 50
    assert admin_review.json()["questions"][1]["selected_option_text"] == "B"
    assert admin_review.json()["questions"][1]["correct_option_text"] == "A"

    admin_summary = client.get(
        f"/api/admin/results/{attempt_id}",
        headers=admin_headers,
    )
    assert admin_summary.status_code == 200, admin_summary.text
    assert admin_summary.json()["obtained_marks"] == 0.5
    admin_list = client.get("/api/admin/results", headers=admin_headers)
    assert admin_list.status_code == 200, admin_list.text
    summary_row = next(row for row in admin_list.json() if row["attempt_id"] == attempt_id)
    assert summary_row["correct_answers"] == 1
    assert summary_row["incorrect_answers"] == 1
    assert summary_row["unanswered_questions"] == 48


def test_excel_structured_paper_upload_and_admin_only_result(tmp_path, monkeypatch):
    import io
    from openpyxl import Workbook

    monkeypatch.setattr(exam_papers, "EXAM_PAPER_UPLOAD_DIR", tmp_path)
    admin_headers = {"Authorization": f"Bearer {_login('hr@example.com')}"}
    exam_now = student_exams_router._exam_schedule_now()

    wb = Workbook()
    ws1 = wb.active
    ws1.title = "Sheet1"
    ws1.append(["S.NO", "Questions", "Option 1", "Option 2", "Option 3", "Option4"])
    ws1.append([1, "What is 5 + 7?", "10", "12", "13", "14"])
    ws1.append([2, "Which language runs in a browser?", "Python", "C", "JavaScript", "Rust"])
    ws2 = wb.create_sheet("Sheet2")
    ws2.append(["S.NO", "Correct Answer"])
    ws2.append([1, "Option 2"])
    ws2.append([2, "C"])
    excel_buffer = io.BytesIO()
    wb.save(excel_buffer)

    create = client.post(
        "/api/exams",
        headers=admin_headers,
        json={
            "title": "Excel Paper Structured Test",
            "exam_code": "EXAM-XLSX-STRUCT-1",
            "duration_minutes": 30,
            "total_questions": 2,
            "total_marks": 10,
            "passing_marks": 5,
            "negative_marking": 0,
            "randomize_questions": False,
            "randomize_options": False,
            "start_window": (exam_now - timedelta(hours=1)).isoformat(),
            "end_window": (exam_now + timedelta(hours=2)).isoformat(),
            "question_rules": [],
        },
    )
    assert create.status_code == 201, create.text
    exam_id = create.json()["id"]

    cand_res = client.post(
        "/api/students",
        headers=admin_headers,
        json={
            "full_name": "Aarav Verma",
            "student_code": "CAND-XLSX-001",
            "email": "aarav.xlsx@example.com",
            "mobile_number": "9876543210",
            "college_name": "Acropolis Institute",
            "branch": "Computer Science",
            "graduation_year": 2026,
            "account_status": "ACTIVE",
            "assigned_exam_id": exam_id,
            "password": "TempPass@123",
        },
    )
    assert cand_res.status_code == 201, cand_res.text

    upload = client.post(
        f"/api/exams/{exam_id}/paper",
        headers=admin_headers,
        files={
            "file": (
                "aptitude_paper.xlsx",
                excel_buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload.status_code == 201, upload.text
    assert upload.json()["answer_key_count"] == 2
    assert upload.json()["answer_key_ready"] is True

    publish = client.post(f"/api/exams/{exam_id}/publish", headers=admin_headers)
    assert publish.status_code == 200, publish.text

    student_login = client.post(
        "/api/auth/login",
        json={"email": "aarav.xlsx@example.com", "password": "TempPass@123", "portal": "STUDENT"},
    )
    assert student_login.status_code == 200, student_login.text
    student_headers = {"Authorization": f"Bearer {student_login.json()['access_token']}"}

    confirm = client.post(
        "/api/student/profile/confirm",
        headers=student_headers,
        json={
            "full_name": "Aarav Verma",
            "mobile_number": "9876543210",
            "registration_number": "CS2026-XLSX-001",
            "branch": "Computer Science",
            "academic_year": "Final Year",
            "graduation_year": 2026,
            "cgpa": 8.5,
            "semester": "8th",
            "marks_10th": 91.5,
            "marks_12th": 89.0,
        },
    )
    assert confirm.status_code == 200, confirm.text
    assert confirm.json()["confirmed"] is True

    started = client.post(
        f"/api/student/exams/{exam_id}/start",
        headers=student_headers,
        json={"consent_given": True, "is_mobile": False},
    )
    assert started.status_code == 200, started.text
    attempt_id = started.json()["attempt_id"]
    session_headers = {
        **student_headers,
        "X-Exam-Session-Token": started.json()["exam_session_token"],
    }

    q_res = client.get(
        f"/api/student/attempts/{attempt_id}/questions",
        headers=session_headers,
    )
    assert q_res.status_code == 200, q_res.text
    q_data = q_res.json()
    assert q_data["paper_exam_mode"] is True
    assert q_data["has_structured_questions"] is True
    assert len(q_data["paper_questions"]) == 2
    assert q_data["paper_questions"][0]["question_text"] == "What is 5 + 7?"
    assert q_data["paper_questions"][0]["option_b"] == "12"
    assert "correct_option" not in q_data["paper_questions"][0]

    raw_download = client.get(
        f"/api/student/attempts/{attempt_id}/paper",
        headers=session_headers,
    )
    assert raw_download.status_code == 403

    for qno, ans in ((1, "B"), (2, "C")):
        save_res = client.post(
            f"/api/student/attempts/{attempt_id}/paper-answers",
            headers=session_headers,
            json={"question_number": qno, "selected_option": ans},
        )
        assert save_res.status_code == 200, save_res.text

    submit_res = client.post(
        f"/api/student/attempts/{attempt_id}/submit",
        headers=session_headers,
        json={"submission_type": "MANUAL"},
    )
    assert submit_res.status_code == 200, submit_res.text

    student_result = client.get(
        f"/api/student/attempts/{attempt_id}/paper-result",
        headers=student_headers,
    )
    assert student_result.status_code == 403

    admin_answers = client.get(
        f"/api/admin/results/{attempt_id}/answers",
        headers=admin_headers,
    )
    assert admin_answers.status_code == 200, admin_answers.text
    assert admin_answers.json()["questions"][0]["question_text"] == "What is 5 + 7?"
    assert admin_answers.json()["questions"][0]["selected_option_text"] == "B. 12"
    assert admin_answers.json()["questions"][0]["correct_option_text"] == "B. 12"

    admin_result = client.get(
        f"/api/admin/results/{attempt_id}",
        headers=admin_headers,
    )
    assert admin_result.status_code == 200, admin_result.text
    assert admin_result.json()["obtained_marks"] == 10.0
    assert admin_result.json()["pass_fail_status"] == "PASS"
