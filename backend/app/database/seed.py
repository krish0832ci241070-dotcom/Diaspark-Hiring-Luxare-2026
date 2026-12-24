from datetime import date, datetime, timedelta
from decimal import Decimal
import json
import os
from sqlalchemy.orm import Session
from app.database.session import Base, engine, SessionLocal, utc_now
from app.models import (
    CampusDrive,
    College,
    DriveCollege,
    ExamExaminerAssignment,
    ExamPaperAnswerKey,
    Examination,
    ExaminationCategory,
    ExaminationQuestionRule,
    ExaminationSecuritySettings,
    InterviewRound,
    Interviewer,
    Permission,
    Question,
    QuestionOption,
    Role,
    RolePermission,
    Student,
    StudentDriveRegistration,
    StudentExaminationAssignment,
    User,
)
from app.security.password import hash_password


CATEGORIES = [
    ("Quantitative Aptitude", "quantitative-aptitude"),
    ("Logical Reasoning", "logical-reasoning"),
    ("Verbal Ability", "verbal-ability"),
    ("Programming Fundamentals", "programming-fundamentals"),
    ("C Programming", "c-programming"),
    ("C++", "cpp"),
    ("Python", "python"),
    ("Java", "java"),
    ("SQL and DBMS", "sql-and-dbms"),
    ("Computer Science Fundamentals", "computer-science-fundamentals"),
    ("Technical Aptitude", "technical-aptitude"),
]


RBAC_PERMISSIONS = [
    ("dashboard:view", "View Admin Dashboard"),
    ("user_management:manage", "Create and manage candidate accounts"),
    ("admin_management:manage", "Create and manage admin/examiner accounts"),
    ("exam_management:manage", "Create and manage examinations"),
    ("exam_management:assigned", "Manage assigned examinations"),
    ("question_management:manage", "Manage question bank"),
    ("proctoring:manage", "Edit proctoring & security settings"),
    ("proctoring:view", "View proctoring & security settings"),
    ("results:manage", "View and review examination results"),
    ("results:assigned", "View results for assigned examinations"),
    ("student:exams", "Access assigned student examinations"),
    ("interviews:assigned", "Conduct assigned candidate interviews"),
]

ROLE_PERMISSION_MAP = {
    "SUPER_ADMIN": [p[0] for p in RBAC_PERMISSIONS],
    "HR_ADMIN": [
        "dashboard:view",
        "user_management:manage",
        "exam_management:manage",
        "question_management:manage",
        "proctoring:manage",
        "proctoring:view",
        "results:manage",
    ],
    "EXAMINER": [
        "dashboard:view",
        "exam_management:assigned",
        "question_management:manage",
        "proctoring:view",
        "results:assigned",
    ],
    "INTERVIEWER": ["interviews:assigned"],
    "STUDENT": ["student:exams"],
}

RBAC_ROLE_SPECS = [
    ("SUPER_ADMIN", "Super Admin", '["*"]'),
    ("HR_ADMIN", "HR / Recruitment Admin", '["user_management:manage","exam_management:manage","results:manage"]'),
    ("EXAMINER", "Examiner", '["exam_management:assigned","question_management:manage","proctoring:view","results:assigned"]'),
    ("INTERVIEWER", "Interviewer / Evaluator", '["interviews:assigned"]'),
    ("STUDENT", "Student", '["student:exams"]'),
]


def ensure_rbac_configuration(db: Session) -> dict[str, Role]:
    """Ensure authorization roles and permissions without creating demo accounts."""
    roles_by_name = {r.name: r for r in db.query(Role).all()}
    for rname, dname, pjson in RBAC_ROLE_SPECS:
        if rname not in roles_by_name:
            role = Role(name=rname, display_name=dname, permissions_json=pjson)
            db.add(role)
            db.flush()
            roles_by_name[rname] = role

    perms_by_name = {p.permission_name: p for p in db.query(Permission).all()}
    for pname, pdesc in RBAC_PERMISSIONS:
        if pname not in perms_by_name:
            perm = Permission(permission_name=pname, description=pdesc)
            db.add(perm)
            db.flush()
            perms_by_name[pname] = perm

    existing_rp = {
        (rp.role_id, rp.permission_id) for rp in db.query(RolePermission).all()
    }
    for rname, perm_names in ROLE_PERMISSION_MAP.items():
        role = roles_by_name[rname]
        for pname in perm_names:
            perm = perms_by_name[pname]
            if (role.id, perm.id) not in existing_rp:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))
                existing_rp.add((role.id, perm.id))

    return roles_by_name


def ensure_rbac_seeded(db: Session) -> None:
    """Ensure RBAC configuration and the demo Examiner exist."""
    roles_by_name = ensure_rbac_configuration(db)

    # Ensure demo examiner exists if exams exist
    examiner_role = roles_by_name["EXAMINER"]
    examiner_user = db.query(User).filter(User.email == "examiner@example.com").first()
    if not examiner_user:
        examiner_user = User(
            role_id=examiner_role.id,
            full_name="Demo Examiner",
            email="examiner@example.com",
            mobile="0000000003",
            password_hash=hash_password(_demo_seed_password()),
            employee_code="DEMO-150",
            department="Assessment",
            account_status="ACTIVE",
            is_active=True,
        )
        db.add(examiner_user)
        db.flush()

    first_exam = db.query(Examination).order_by(Examination.created_at.asc()).first()
    if first_exam:
        has_assign = (
            db.query(ExamExaminerAssignment)
            .filter(
                ExamExaminerAssignment.exam_id == first_exam.id,
                ExamExaminerAssignment.user_id == examiner_user.id,
            )
            .first()
        )
        if not has_assign:
            db.add(ExamExaminerAssignment(exam_id=first_exam.id, user_id=examiner_user.id))

    db.commit()


def _demo_seed_password() -> str:
    password = os.getenv("DEMO_SEED_PASSWORD", "").strip()
    if not password:
        raise RuntimeError(
            "Set a unique DEMO_SEED_PASSWORD before enabling demo-data seeding."
        )
    return password


def seed_database(db: Session) -> None:
    if db.query(Role).count() > 0:
        ensure_rbac_seeded(db)
        return

    demo_password = _demo_seed_password()
    role_super = Role(name="SUPER_ADMIN", display_name="Super Admin", permissions_json='["*"]')
    role_hr = Role(name="HR_ADMIN", display_name="HR / Recruitment Admin", permissions_json='["hr:*"]')
    role_iv = Role(name="INTERVIEWER", display_name="Interviewer / Evaluator", permissions_json='["interviews:assigned"]')
    role_stu = Role(name="STUDENT", display_name="Student", permissions_json='["student:self"]')
    db.add_all([role_super, role_hr, role_iv, role_stu])
    db.flush()

    u_super = User(
        role_id=role_super.id,
        full_name="Demo Super Admin",
        email="admin@example.com",
        mobile="0000000001",
        password_hash=hash_password(demo_password),
        employee_code="DEMO-001",
        department="Administration",
    )
    u_hr = User(
        role_id=role_hr.id,
        full_name="Demo HR Admin",
        email="hr@example.com",
        mobile="0000000002",
        password_hash=hash_password(demo_password),
        employee_code="DEMO-042",
        department="Recruitment",
    )
    u_iv = User(
        role_id=role_iv.id,
        full_name="Demo Interviewer",
        email="interviewer@example.com",
        mobile="0000000004",
        password_hash=hash_password(demo_password),
        employee_code="DEMO-118",
        department="Engineering",
    )
    u_stu1 = User(
        role_id=role_stu.id,
        full_name="Candidate One",
        email="candidate1@example.com",
        mobile="0000000011",
        password_hash=hash_password(demo_password),
    )
    u_stu2 = User(
        role_id=role_stu.id,
        full_name="Candidate Two",
        email="candidate2@example.com",
        mobile="0000000012",
        password_hash=hash_password(demo_password),
    )
    db.add_all([u_super, u_hr, u_iv, u_stu1, u_stu2])
    db.flush()

    db.add(
        Interviewer(
            user_id=u_iv.id,
            designation="Principal Software Engineer",
            expertise_areas="Python, FastAPI, SQL Server, System Design",
        )
    )

    c1 = College(
        name="Shri Govindram Seksaria Institute of Technology and Science",
        code="SGSITS",
        city="Indore",
        state="Madhya Pradesh",
        tpo_name="Demo Contact One",
        tpo_email="contact1@example.com",
    )
    c2 = College(
        name="Institute of Engineering and Technology, DAVV",
        code="IET-DAVV",
        city="Indore",
        state="Madhya Pradesh",
        tpo_name="Demo Contact Two",
        tpo_email="contact2@example.com",
    )
    db.add_all([c1, c2])
    db.flush()

    s1 = Student(
        user_id=u_stu1.id,
        college_id=c1.id,
        student_code="DEMO-2026-001",
        registration_number="DEMO-REG-001",
        full_name="Candidate One",
        email="candidate1@example.com",
        mobile_number="0000000011",
        branch="Computer Science",
        academic_year="Final Year",
        graduation_year=2026,
        cgpa=Decimal("8.65"),
        semester="8th",
        marks_10th=Decimal("91.20"),
        marks_12th=Decimal("89.40"),
        created_at=datetime(2025, 12, 30),
    )
    s2 = Student(
        user_id=u_stu2.id,
        college_id=c2.id,
        student_code="DEMO-2026-002",
        registration_number="DEMO-REG-002",
        full_name="Candidate Two",
        email="candidate2@example.com",
        mobile_number="0000000012",
        branch="Information Technology",
        academic_year="Final Year",
        graduation_year=2026,
        cgpa=Decimal("8.90"),
        semester="8th",
        marks_10th=Decimal("93.00"),
        marks_12th=Decimal("90.50"),
        created_at=datetime(2025, 12, 30),
    )
    db.add_all([s1, s2])
    db.flush()

    drive = CampusDrive(
        drive_code="DSP-IND-2026",
        title="Diaspark Campus Recruitment Drive 2026",
        description="Graduate Engineer Trainee campus drive for partner engineering colleges.",
        drive_date=date(2026, 12, 28),
        location="Diaspark Indore Campus / Online",
        eligible_branches_json=json.dumps(["Computer Science", "Information Technology"]),
        eligible_years_json=json.dumps(["Final Year"]),
        registration_limit=500,
        rounds_config_json=json.dumps(["Online Aptitude Assessment", "Technical Interview", "HR Round"]),
        created_by=u_hr.id,
    )
    db.add(drive)
    db.flush()

    db.add_all([
        DriveCollege(drive_id=drive.id, college_id=c1.id),
        DriveCollege(drive_id=drive.id, college_id=c2.id),
        StudentDriveRegistration(drive_id=drive.id, student_id=s1.id),
        StudentDriveRegistration(drive_id=drive.id, student_id=s2.id),
    ])

    cat_map = {}
    for name, slug in CATEGORIES:
        cat = ExaminationCategory(name=name, slug=slug)
        db.add(cat)
        cat_map[name] = cat
    db.flush()

    sample_questions = [
        (
            "Quantitative Aptitude",
            "A train running at 72 km/hr crosses a pole in 15 seconds. What is the length of the train?",
            "EASY",
            [("A", "250 meters", False), ("B", "300 meters", True), ("C", "350 meters", False), ("D", "200 meters", False)],
        ),
        (
            "Logical Reasoning",
            "Find the next number in the series: 3, 9, 27, 81, ?",
            "EASY",
            [("A", "162", False), ("B", "216", False), ("C", "243", True), ("D", "324", False)],
        ),
        (
            "Verbal Ability",
            "Choose the word most nearly opposite in meaning to 'EPHEMERAL'.",
            "MEDIUM",
            [("A", "Transient", False), ("B", "Permanent", True), ("C", "Fragile", False), ("D", "Brief", False)],
        ),
        (
            "Python",
            "What is the average time complexity of looking up a key in a Python dictionary?",
            "EASY",
            [("A", "O(1)", True), ("B", "O(log n)", False), ("C", "O(n)", False), ("D", "O(n log n)", False)],
        ),
        (
            "SQL and DBMS",
            "Which SQL isolation level prevents dirty reads, non-repeatable reads, and phantom reads?",
            "HARD",
            [("A", "READ COMMITTED", False), ("B", "REPEATABLE READ", False), ("C", "SERIALIZABLE", True), ("D", "READ UNCOMMITTED", False)],
        ),
        (
            "Computer Science Fundamentals",
            "Which CPU scheduling algorithm may cause starvation for long-running processes?",
            "MEDIUM",
            [("A", "Round Robin", False), ("B", "FIFO", False), ("C", "Shortest Job First", True), ("D", "Multilevel Feedback Queue", False)],
        ),
    ]

    for cat_name, text, diff, opts in sample_questions:
        q = Question(
            category_id=cat_map[cat_name].id,
            question_text=text,
            difficulty=diff,
            marks=Decimal("2.00"),
            negative_marks=Decimal("0.50"),
            created_by=u_hr.id,
        )
        db.add(q)
        db.flush()
        for label, otext, is_corr in opts:
            db.add(QuestionOption(question_id=q.id, option_label=label, option_text=otext, is_correct=is_corr))

    now = utc_now()
    exam = Examination(
        drive_id=drive.id,
        title="Diaspark Aptitude & Technical Assessment - Round 1",
        exam_code="EXAM-DSP-2026-R1",
        description="Combined quantitative, logical, verbal, and core technical screening test.",
        instructions="1. Do not switch tabs or exit fullscreen.\n2. Negative marking of 0.5 applies per wrong answer.",
        duration_minutes=30,
        total_questions=6,
        total_marks=Decimal("12.00"),
        passing_marks=Decimal("6.00"),
        start_window=now - timedelta(days=1),
        end_window=now + timedelta(days=365),
        status="PUBLISHED",
        is_published=True,
        created_by=u_hr.id,
    )
    db.add(exam)
    db.flush()

    for cname in ["Quantitative Aptitude", "Logical Reasoning", "Verbal Ability", "Python", "SQL and DBMS", "Computer Science Fundamentals"]:
        db.add(ExaminationQuestionRule(exam_id=exam.id, category_id=cat_map[cname].id, question_count=1))

    db.add(ExaminationSecuritySettings(exam_id=exam.id))
    db.add_all([
        StudentExaminationAssignment(exam_id=exam.id, student_id=s1.id, assigned_by=u_hr.id),
        StudentExaminationAssignment(exam_id=exam.id, student_id=s2.id, assigned_by=u_hr.id),
        InterviewRound(
            drive_id=drive.id,
            round_name="Round 1: Technical Interview",
            round_order=1,
            interview_type="TECHNICAL",
            description="Core programming, SQL, and problem-solving evaluation.",
        ),
    ])
    db.commit()
    ensure_rbac_seeded(db)


def _ensure_mssql_columns() -> None:
    if engine.dialect.name != "mssql":
        return
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text("""
            IF COL_LENGTH('dbo.students', 'semester') IS NULL
                ALTER TABLE dbo.students ADD semester NVARCHAR(20) NULL;
            IF COL_LENGTH('dbo.students', 'marks_10th') IS NULL
                ALTER TABLE dbo.students ADD marks_10th DECIMAL(5,2) NULL;
            IF COL_LENGTH('dbo.students', 'marks_12th') IS NULL
                ALTER TABLE dbo.students ADD marks_12th DECIMAL(5,2) NULL;
            IF COL_LENGTH('dbo.users', 'account_status') IS NULL
                ALTER TABLE dbo.users ADD account_status NVARCHAR(20) NOT NULL CONSTRAINT DF_users_account_status_mig DEFAULT N'ACTIVE';
            IF COL_LENGTH('dbo.users', 'created_by') IS NULL
                ALTER TABLE dbo.users ADD created_by UNIQUEIDENTIFIER NULL;
            IF OBJECT_ID('dbo.exam_paper_answer_keys', 'U') IS NOT NULL
            BEGIN
                IF COL_LENGTH('dbo.exam_paper_answer_keys', 'question_text') IS NULL
                    ALTER TABLE dbo.exam_paper_answer_keys ADD question_text NVARCHAR(MAX) NULL;
                IF COL_LENGTH('dbo.exam_paper_answer_keys', 'option_a') IS NULL
                    ALTER TABLE dbo.exam_paper_answer_keys ADD option_a NVARCHAR(MAX) NULL;
                IF COL_LENGTH('dbo.exam_paper_answer_keys', 'option_b') IS NULL
                    ALTER TABLE dbo.exam_paper_answer_keys ADD option_b NVARCHAR(MAX) NULL;
                IF COL_LENGTH('dbo.exam_paper_answer_keys', 'option_c') IS NULL
                    ALTER TABLE dbo.exam_paper_answer_keys ADD option_c NVARCHAR(MAX) NULL;
                IF COL_LENGTH('dbo.exam_paper_answer_keys', 'option_d') IS NULL
                    ALTER TABLE dbo.exam_paper_answer_keys ADD option_d NVARCHAR(MAX) NULL;
            END
        """))


def _backfill_uploaded_excel_papers() -> None:
    """Syncs already-uploaded Excel exam papers that have 0 answer-key rows yet."""
    from pathlib import Path
    from app.services import exam_papers
    from app.services.excel_paper_parser import parse_excel_paper_workbook, split_total_marks

    db = SessionLocal()
    try:
        exams = db.query(Examination).filter(Examination.paper_file_path.isnot(None)).all()
        for exam in exams:
            ext = Path(exam.paper_file_path or "").suffix.lower()
            if ext not in {".xlsx", ".xls"}:
                continue
            existing_count = db.query(ExamPaperAnswerKey).filter(ExamPaperAnswerKey.exam_id == exam.id).count()
            if existing_count > 0:
                continue
            paper_path = exam_papers.EXAM_PAPER_UPLOAD_DIR / Path(exam.paper_file_path).name
            if not paper_path.is_file():
                continue
            parsed = parse_excel_paper_workbook(paper_path.read_bytes())
            questions = parsed.get("questions") or {}
            answer_keys = parsed.get("answer_keys") or {}
            q_nums = sorted(answer_keys.keys())
            if not q_nums or q_nums != list(range(1, len(q_nums) + 1)):
                continue
            if len(q_nums) != exam.total_questions:
                exam.total_questions = len(q_nums)
            marks_list = split_total_marks(Decimal(exam.total_marks), len(q_nums))
            for idx, q_num in enumerate(q_nums):
                ak = answer_keys[q_num]
                qdata = questions.get(q_num, {})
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
                        negative_marks=Decimal(ak.get("negative_marks") or 0),
                    )
                )
        db.commit()
    finally:
        db.close()


def init_and_seed() -> None:
    Base.metadata.create_all(bind=engine)
    _ensure_mssql_columns()
    _backfill_uploaded_excel_papers()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
