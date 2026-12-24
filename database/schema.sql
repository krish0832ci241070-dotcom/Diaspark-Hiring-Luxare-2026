-- ============================================================================
-- Diaspark Hiring - Online Recruitment, Aptitude & Interview Management System
-- Microsoft SQL Server (T-SQL) Relational Database Schema (33 Tables, INT IDENTITY keys)
-- ============================================================================

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

-- ============================================================================
-- SECTION 1: AUTHENTICATION (Tables 1 - 3)
-- ============================================================================

-- 1. roles
CREATE TABLE dbo.roles (
    id              INT IDENTITY(1,1) NOT NULL,
    name            NVARCHAR(50)     NOT NULL,
    display_name    NVARCHAR(100)    NOT NULL,
    description     NVARCHAR(255)    NULL,
    permissions_json NVARCHAR(MAX)   NULL,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_roles_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_roles_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_roles PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_roles_name UNIQUE (name)
);
GO

-- 2. users
CREATE TABLE dbo.users (
    id              INT IDENTITY(1,1) NOT NULL,
    role_id         INT NOT NULL,
    full_name       NVARCHAR(150)    NOT NULL,
    email           NVARCHAR(255)    NOT NULL,
    mobile          NVARCHAR(20)     NULL,
    password_hash   NVARCHAR(512)    NOT NULL,
    employee_code   NVARCHAR(50)     NULL,
    department      NVARCHAR(100)    NULL,
    account_status  NVARCHAR(20)     NOT NULL CONSTRAINT DF_users_account_status DEFAULT N'ACTIVE',
    created_by      INT NULL,
    is_active       BIT              NOT NULL CONSTRAINT DF_users_is_active DEFAULT 1,
    last_login_at   DATETIME2(3)     NULL,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_users_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_users_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_users PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_users_email UNIQUE (email),
    CONSTRAINT FK_users_role FOREIGN KEY (role_id) REFERENCES dbo.roles(id) ON DELETE NO ACTION,
    CONSTRAINT FK_users_created_by FOREIGN KEY (created_by) REFERENCES dbo.users(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_users_role_id ON dbo.users(role_id);
CREATE NONCLUSTERED INDEX IX_users_is_active ON dbo.users(is_active);
GO

-- 2b. permissions
CREATE TABLE dbo.permissions (
    id              INT IDENTITY(1,1) NOT NULL,
    permission_name NVARCHAR(100)    NOT NULL,
    description     NVARCHAR(255)    NULL,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_permissions_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_permissions_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_permissions PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_permissions_name UNIQUE (permission_name)
);
GO

-- 2c. role_permissions
CREATE TABLE dbo.role_permissions (
    id              INT IDENTITY(1,1) NOT NULL,
    role_id         INT NOT NULL,
    permission_id   INT NOT NULL,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_role_permissions_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_role_permissions_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_role_permissions PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_role_permissions_pair UNIQUE (role_id, permission_id),
    CONSTRAINT FK_rp_role FOREIGN KEY (role_id) REFERENCES dbo.roles(id) ON DELETE CASCADE,
    CONSTRAINT FK_rp_permission FOREIGN KEY (permission_id) REFERENCES dbo.permissions(id) ON DELETE CASCADE
);
GO

-- 3. user_sessions
CREATE TABLE dbo.user_sessions (
    id                  INT IDENTITY(1,1) NOT NULL,
    user_id             INT NOT NULL,
    session_jti         NVARCHAR(128)    NOT NULL,
    refresh_token_hash  NVARCHAR(512)    NOT NULL,
    ip_address          NVARCHAR(64)     NULL,
    user_agent          NVARCHAR(512)    NULL,
    device_fingerprint  NVARCHAR(255)    NULL,
    is_active           BIT              NOT NULL CONSTRAINT DF_user_sessions_is_active DEFAULT 1,
    expires_at          DATETIME2(3)     NOT NULL,
    revoked_at          DATETIME2(3)     NULL,
    created_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_user_sessions_created_at DEFAULT SYSUTCDATETIME(),
    updated_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_user_sessions_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_user_sessions PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_user_sessions_jti UNIQUE (session_jti),
    CONSTRAINT FK_user_sessions_user FOREIGN KEY (user_id) REFERENCES dbo.users(id) ON DELETE CASCADE
);
GO
CREATE NONCLUSTERED INDEX IX_user_sessions_user_active ON dbo.user_sessions(user_id, is_active);
GO

-- ============================================================================
-- SECTION 2: COLLEGE AND RECRUITMENT (Tables 4 - 8)
-- ============================================================================

-- 4. colleges
CREATE TABLE dbo.colleges (
    id                  INT IDENTITY(1,1) NOT NULL,
    name                NVARCHAR(255)    NOT NULL,
    code                NVARCHAR(50)     NOT NULL,
    city                NVARCHAR(100)    NOT NULL,
    state               NVARCHAR(100)    NOT NULL,
    address             NVARCHAR(500)    NULL,
    tpo_name            NVARCHAR(150)    NULL,
    tpo_email           NVARCHAR(255)    NULL,
    tpo_phone           NVARCHAR(20)     NULL,
    is_active           BIT              NOT NULL CONSTRAINT DF_colleges_is_active DEFAULT 1,
    created_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_colleges_created_at DEFAULT SYSUTCDATETIME(),
    updated_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_colleges_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_colleges PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_colleges_code UNIQUE (code)
);
GO
CREATE NONCLUSTERED INDEX IX_colleges_name ON dbo.colleges(name);
GO

-- 5. students
CREATE TABLE dbo.students (
    id                      INT IDENTITY(1,1) NOT NULL,
    user_id                 INT NOT NULL,
    college_id              INT NOT NULL,
    student_code            NVARCHAR(60)     NOT NULL,
    registration_number     NVARCHAR(100)    NOT NULL,
    full_name               NVARCHAR(150)    NOT NULL,
    email                   NVARCHAR(255)    NOT NULL,
    mobile_number           NVARCHAR(20)     NOT NULL,
    branch                  NVARCHAR(100)    NOT NULL,
    academic_year           NVARCHAR(30)     NOT NULL,
    graduation_year         INT              NOT NULL,
    cgpa                    DECIMAL(4,2)     NULL,
    semester                NVARCHAR(20)     NULL,
    marks_10th              DECIMAL(5,2)     NULL,
    marks_12th              DECIMAL(5,2)     NULL,
    resume_url              NVARCHAR(500)    NULL,
    is_active               BIT              NOT NULL CONSTRAINT DF_students_is_active DEFAULT 1,
    created_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_students_created_at DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_students_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_students PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_students_user_id UNIQUE (user_id),
    CONSTRAINT UQ_students_student_code UNIQUE (student_code),
    CONSTRAINT UQ_students_email UNIQUE (email),
    CONSTRAINT UQ_students_college_reg UNIQUE (college_id, registration_number),
    CONSTRAINT FK_students_user FOREIGN KEY (user_id) REFERENCES dbo.users(id) ON DELETE NO ACTION,
    CONSTRAINT FK_students_college FOREIGN KEY (college_id) REFERENCES dbo.colleges(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_students_college_branch ON dbo.students(college_id, branch);
CREATE NONCLUSTERED INDEX IX_students_graduation_year ON dbo.students(graduation_year);
GO

-- 6. campus_drives
CREATE TABLE dbo.campus_drives (
    id                      INT IDENTITY(1,1) NOT NULL,
    drive_code              NVARCHAR(50)     NOT NULL,
    title                   NVARCHAR(255)    NOT NULL,
    description             NVARCHAR(MAX)    NULL,
    drive_date              DATE             NOT NULL,
    location                NVARCHAR(255)    NOT NULL,
    eligible_branches_json  NVARCHAR(MAX)    NOT NULL,
    eligible_years_json     NVARCHAR(MAX)    NOT NULL,
    registration_limit      INT              NULL,
    rounds_config_json      NVARCHAR(MAX)    NULL,
    is_active               BIT              NOT NULL CONSTRAINT DF_campus_drives_is_active DEFAULT 1,
    created_by              INT NOT NULL,
    created_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_campus_drives_created_at DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_campus_drives_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_campus_drives PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_campus_drives_code UNIQUE (drive_code),
    CONSTRAINT CK_campus_drives_limit CHECK (registration_limit IS NULL OR registration_limit > 0),
    CONSTRAINT FK_campus_drives_created_by FOREIGN KEY (created_by) REFERENCES dbo.users(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_campus_drives_date_active ON dbo.campus_drives(drive_date, is_active);
GO

-- 7. drive_colleges
CREATE TABLE dbo.drive_colleges (
    id              INT IDENTITY(1,1) NOT NULL,
    drive_id        INT NOT NULL,
    college_id      INT NOT NULL,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_drive_colleges_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_drive_colleges_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_drive_colleges PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_drive_colleges_pair UNIQUE (drive_id, college_id),
    CONSTRAINT FK_drive_colleges_drive FOREIGN KEY (drive_id) REFERENCES dbo.campus_drives(id) ON DELETE CASCADE,
    CONSTRAINT FK_drive_colleges_college FOREIGN KEY (college_id) REFERENCES dbo.colleges(id) ON DELETE NO ACTION
);
GO

-- 8. student_drive_registrations
CREATE TABLE dbo.student_drive_registrations (
    id                  INT IDENTITY(1,1) NOT NULL,
    drive_id            INT NOT NULL,
    student_id          INT NOT NULL,
    registration_status NVARCHAR(30)     NOT NULL CONSTRAINT DF_sdr_status DEFAULT N'REGISTERED',
    registered_at       DATETIME2(3)     NOT NULL CONSTRAINT DF_sdr_registered_at DEFAULT SYSUTCDATETIME(),
    created_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_sdr_created_at DEFAULT SYSUTCDATETIME(),
    updated_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_sdr_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_student_drive_registrations PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_sdr_drive_student UNIQUE (drive_id, student_id),
    CONSTRAINT CK_sdr_status CHECK (registration_status IN (N'REGISTERED', N'SHORTLISTED', N'DISQUALIFIED', N'WITHDRAWN')),
    CONSTRAINT FK_sdr_drive FOREIGN KEY (drive_id) REFERENCES dbo.campus_drives(id) ON DELETE NO ACTION,
    CONSTRAINT FK_sdr_student FOREIGN KEY (student_id) REFERENCES dbo.students(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_sdr_student_id ON dbo.student_drive_registrations(student_id);
GO

-- ============================================================================
-- SECTION 3: EXAMINATION MANAGEMENT (Tables 9 - 18)
-- ============================================================================

-- 9. examinations
CREATE TABLE dbo.examinations (
    id                  INT IDENTITY(1,1) NOT NULL,
    drive_id            INT NOT NULL,
    title               NVARCHAR(255)    NOT NULL,
    exam_code           NVARCHAR(60)     NOT NULL,
    description         NVARCHAR(MAX)    NULL,
    instructions        NVARCHAR(MAX)    NULL,
    duration_minutes    INT              NOT NULL,
    total_questions     INT              NOT NULL,
    total_marks         DECIMAL(8,2)     NOT NULL,
    passing_marks       DECIMAL(8,2)     NOT NULL,
    start_window        DATETIME2(3)     NOT NULL,
    end_window          DATETIME2(3)     NOT NULL,
    status              NVARCHAR(30)     NOT NULL CONSTRAINT DF_examinations_status DEFAULT N'DRAFT',
    is_published        BIT              NOT NULL CONSTRAINT DF_examinations_published DEFAULT 0,
    created_by          INT NOT NULL,
    created_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_examinations_created_at DEFAULT SYSUTCDATETIME(),
    updated_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_examinations_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_examinations PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_examinations_code UNIQUE (exam_code),
    CONSTRAINT CK_examinations_duration CHECK (duration_minutes > 0),
    CONSTRAINT CK_examinations_questions CHECK (total_questions > 0),
    CONSTRAINT CK_examinations_marks CHECK (total_marks > 0 AND passing_marks >= 0 AND passing_marks <= total_marks),
    CONSTRAINT CK_examinations_window CHECK (end_window > start_window),
    CONSTRAINT CK_examinations_status CHECK (status IN (N'DRAFT', N'PUBLISHED', N'ACTIVE', N'COMPLETED', N'ARCHIVED')),
    CONSTRAINT FK_examinations_drive FOREIGN KEY (drive_id) REFERENCES dbo.campus_drives(id) ON DELETE NO ACTION,
    CONSTRAINT FK_examinations_created_by FOREIGN KEY (created_by) REFERENCES dbo.users(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_examinations_drive_status ON dbo.examinations(drive_id, status);
GO

-- Examiner assignments
CREATE TABLE dbo.exam_examiners (
    id              INT IDENTITY(1,1) NOT NULL,
    exam_id         INT NOT NULL,
    user_id         INT NOT NULL,
    assigned_by     INT NULL,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_exam_examiners_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_exam_examiners_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_exam_examiners PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_exam_examiners_pair UNIQUE (exam_id, user_id),
    CONSTRAINT FK_exam_examiners_exam FOREIGN KEY (exam_id) REFERENCES dbo.examinations(id) ON DELETE CASCADE,
    CONSTRAINT FK_exam_examiners_user FOREIGN KEY (user_id) REFERENCES dbo.users(id) ON DELETE CASCADE,
    CONSTRAINT FK_exam_examiners_assigned_by FOREIGN KEY (assigned_by) REFERENCES dbo.users(id) ON DELETE NO ACTION
);
GO

-- 10. examination_categories
CREATE TABLE dbo.examination_categories (
    id              INT IDENTITY(1,1) NOT NULL,
    name            NVARCHAR(120)    NOT NULL,
    slug            NVARCHAR(120)    NOT NULL,
    description     NVARCHAR(500)    NULL,
    is_active       BIT              NOT NULL CONSTRAINT DF_exam_categories_active DEFAULT 1,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_exam_categories_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_exam_categories_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_examination_categories PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_exam_categories_name UNIQUE (name),
    CONSTRAINT UQ_exam_categories_slug UNIQUE (slug)
);
GO

-- 11. questions
CREATE TABLE dbo.questions (
    id              INT IDENTITY(1,1) NOT NULL,
    category_id     INT NOT NULL,
    question_text   NVARCHAR(MAX)    NOT NULL,
    difficulty      NVARCHAR(20)     NOT NULL CONSTRAINT DF_questions_difficulty DEFAULT N'MEDIUM',
    marks           DECIMAL(6,2)     NOT NULL CONSTRAINT DF_questions_marks DEFAULT 1.00,
    negative_marks  DECIMAL(6,2)     NOT NULL CONSTRAINT DF_questions_negative_marks DEFAULT 0.00,
    explanation     NVARCHAR(MAX)    NULL,
    is_active       BIT              NOT NULL CONSTRAINT DF_questions_is_active DEFAULT 1,
    created_by      INT NOT NULL,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_questions_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_questions_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_questions PRIMARY KEY CLUSTERED (id),
    CONSTRAINT CK_questions_difficulty CHECK (difficulty IN (N'EASY', N'MEDIUM', N'HARD')),
    CONSTRAINT CK_questions_marks CHECK (marks > 0 AND negative_marks >= 0),
    CONSTRAINT FK_questions_category FOREIGN KEY (category_id) REFERENCES dbo.examination_categories(id) ON DELETE NO ACTION,
    CONSTRAINT FK_questions_created_by FOREIGN KEY (created_by) REFERENCES dbo.users(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_questions_cat_diff_active ON dbo.questions(category_id, difficulty, is_active);
GO

-- 12. question_options (Correct answer stored strictly here; never returned to student DTOs)
CREATE TABLE dbo.question_options (
    id              INT IDENTITY(1,1) NOT NULL,
    question_id     INT NOT NULL,
    option_label    NCHAR(1)         NOT NULL,
    option_text     NVARCHAR(MAX)    NOT NULL,
    is_correct      BIT              NOT NULL CONSTRAINT DF_question_options_is_correct DEFAULT 0,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_question_options_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_question_options_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_question_options PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_question_options_label UNIQUE (question_id, option_label),
    CONSTRAINT CK_question_options_label CHECK (option_label IN (N'A', N'B', N'C', N'D')),
    CONSTRAINT FK_question_options_question FOREIGN KEY (question_id) REFERENCES dbo.questions(id) ON DELETE CASCADE
);
GO
CREATE NONCLUSTERED INDEX IX_question_options_question_id ON dbo.question_options(question_id);
GO

-- 13. examination_question_rules
CREATE TABLE dbo.examination_question_rules (
    id              INT IDENTITY(1,1) NOT NULL,
    exam_id         INT NOT NULL,
    category_id     INT NOT NULL,
    difficulty      NVARCHAR(20)     NULL,
    question_count  INT              NOT NULL,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_exam_q_rules_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_exam_q_rules_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_examination_question_rules PRIMARY KEY CLUSTERED (id),
    CONSTRAINT CK_eqr_difficulty CHECK (difficulty IS NULL OR difficulty IN (N'EASY', N'MEDIUM', N'HARD')),
    CONSTRAINT CK_eqr_count CHECK (question_count > 0),
    CONSTRAINT FK_eqr_exam FOREIGN KEY (exam_id) REFERENCES dbo.examinations(id) ON DELETE CASCADE,
    CONSTRAINT FK_eqr_category FOREIGN KEY (category_id) REFERENCES dbo.examination_categories(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_eqr_exam_id ON dbo.examination_question_rules(exam_id);
GO

-- 14. student_examination_assignments
CREATE TABLE dbo.student_examination_assignments (
    id              INT IDENTITY(1,1) NOT NULL,
    exam_id         INT NOT NULL,
    student_id      INT NOT NULL,
    assigned_by     INT NOT NULL,
    status          NVARCHAR(30)     NOT NULL CONSTRAINT DF_sea_status DEFAULT N'ASSIGNED',
    assigned_at     DATETIME2(3)     NOT NULL CONSTRAINT DF_sea_assigned_at DEFAULT SYSUTCDATETIME(),
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_sea_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_sea_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_student_examination_assignments PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_sea_exam_student UNIQUE (exam_id, student_id),
    CONSTRAINT CK_sea_status CHECK (status IN (N'ASSIGNED', N'IN_PROGRESS', N'SUBMITTED', N'AUTO_SUBMITTED', N'EXPIRED', N'REVOKED')),
    CONSTRAINT FK_sea_exam FOREIGN KEY (exam_id) REFERENCES dbo.examinations(id) ON DELETE NO ACTION,
    CONSTRAINT FK_sea_student FOREIGN KEY (student_id) REFERENCES dbo.students(id) ON DELETE NO ACTION,
    CONSTRAINT FK_sea_assigned_by FOREIGN KEY (assigned_by) REFERENCES dbo.users(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_sea_student_status ON dbo.student_examination_assignments(student_id, status);
GO

-- 15. student_examination_attempts
CREATE TABLE dbo.student_examination_attempts (
    id                  INT IDENTITY(1,1) NOT NULL,
    assignment_id       INT NOT NULL,
    exam_id             INT NOT NULL,
    student_id          INT NOT NULL,
    attempt_number      INT              NOT NULL CONSTRAINT DF_attempts_num DEFAULT 1,
    status              NVARCHAR(30)     NOT NULL CONSTRAINT DF_attempts_status DEFAULT N'IN_PROGRESS',
    started_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_attempts_started_at DEFAULT SYSUTCDATETIME(),
    must_submit_at      DATETIME2(3)     NOT NULL,
    submitted_at        DATETIME2(3)     NULL,
    submission_type     NVARCHAR(30)     NULL,
    violation_count     INT              NOT NULL CONSTRAINT DF_attempts_violations DEFAULT 0,
    is_locked           BIT              NOT NULL CONSTRAINT DF_attempts_locked DEFAULT 0,
    client_ip           NVARCHAR(64)     NULL,
    user_agent          NVARCHAR(512)    NULL,
    created_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_attempts_created_at DEFAULT SYSUTCDATETIME(),
    updated_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_attempts_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_student_examination_attempts PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_attempts_assignment_num UNIQUE (assignment_id, attempt_number),
    CONSTRAINT CK_attempts_status CHECK (status IN (N'IN_PROGRESS', N'SUBMITTED', N'AUTO_SUBMITTED', N'EXPIRED')),
    CONSTRAINT CK_attempts_sub_type CHECK (submission_type IS NULL OR submission_type IN (N'MANUAL', N'TIMER_EXPIRED', N'VIOLATION_THRESHOLD', N'ADMIN_FORCED')),
    CONSTRAINT FK_attempts_assignment FOREIGN KEY (assignment_id) REFERENCES dbo.student_examination_assignments(id) ON DELETE NO ACTION,
    CONSTRAINT FK_attempts_exam FOREIGN KEY (exam_id) REFERENCES dbo.examinations(id) ON DELETE NO ACTION,
    CONSTRAINT FK_attempts_student FOREIGN KEY (student_id) REFERENCES dbo.students(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_attempts_exam_status ON dbo.student_examination_attempts(exam_id, status);
CREATE NONCLUSTERED INDEX IX_attempts_student_id ON dbo.student_examination_attempts(student_id);
GO

-- 16. attempt_questions (Stores the fixed randomized paper & option order per attempt)
CREATE TABLE dbo.attempt_questions (
    id                  INT IDENTITY(1,1) NOT NULL,
    attempt_id          INT NOT NULL,
    question_id         INT NOT NULL,
    question_order      INT              NOT NULL,
    option_order_json   NVARCHAR(500)    NOT NULL,
    created_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_attempt_q_created_at DEFAULT SYSUTCDATETIME(),
    updated_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_attempt_q_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_attempt_questions PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_attempt_q_unique UNIQUE (attempt_id, question_id),
    CONSTRAINT UQ_attempt_q_order UNIQUE (attempt_id, question_order),
    CONSTRAINT FK_attempt_q_attempt FOREIGN KEY (attempt_id) REFERENCES dbo.student_examination_attempts(id) ON DELETE CASCADE,
    CONSTRAINT FK_attempt_q_question FOREIGN KEY (question_id) REFERENCES dbo.questions(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_attempt_questions_attempt_id ON dbo.attempt_questions(attempt_id);
GO

-- 17. student_answers
CREATE TABLE dbo.student_answers (
    id                  INT IDENTITY(1,1) NOT NULL,
    attempt_id          INT NOT NULL,
    attempt_question_id INT NOT NULL,
    selected_option_id  INT NULL,
    is_marked_for_review BIT             NOT NULL CONSTRAINT DF_sa_review DEFAULT 0,
    answered_at         DATETIME2(3)     NULL,
    created_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_sa_created_at DEFAULT SYSUTCDATETIME(),
    updated_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_sa_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_student_answers PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_student_answers_aq UNIQUE (attempt_id, attempt_question_id),
    CONSTRAINT FK_sa_attempt FOREIGN KEY (attempt_id) REFERENCES dbo.student_examination_attempts(id) ON DELETE NO ACTION,
    CONSTRAINT FK_sa_attempt_question FOREIGN KEY (attempt_question_id) REFERENCES dbo.attempt_questions(id) ON DELETE NO ACTION,
    CONSTRAINT FK_sa_option FOREIGN KEY (selected_option_id) REFERENCES dbo.question_options(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_student_answers_attempt_id ON dbo.student_answers(attempt_id);
GO

-- 18. examination_results (Confidential HR/Admin evaluation record)
CREATE TABLE dbo.examination_results (
    id                      INT IDENTITY(1,1) NOT NULL,
    attempt_id              INT NOT NULL,
    total_questions         INT              NOT NULL,
    attempted_questions     INT              NOT NULL,
    correct_answers         INT              NOT NULL,
    incorrect_answers       INT              NOT NULL,
    unanswered_questions    INT              NOT NULL,
    total_marks             DECIMAL(8,2)     NOT NULL,
    obtained_marks          DECIMAL(8,2)     NOT NULL,
    negative_marks          DECIMAL(8,2)     NOT NULL,
    percentage              DECIMAL(6,2)     NOT NULL,
    passing_marks           DECIMAL(8,2)     NOT NULL,
    pass_fail_status        NVARCHAR(20)     NOT NULL,
    time_taken_seconds      INT              NOT NULL,
    proctoring_review_status NVARCHAR(30)    NOT NULL CONSTRAINT DF_er_proc_status DEFAULT N'PENDING',
    hr_remarks              NVARCHAR(MAX)    NULL,
    is_manually_overridden  BIT              NOT NULL CONSTRAINT DF_er_overridden DEFAULT 0,
    override_reason         NVARCHAR(500)    NULL,
    overridden_by           INT NULL,
    overridden_at           DATETIME2(3)     NULL,
    evaluated_at            DATETIME2(3)     NOT NULL CONSTRAINT DF_er_evaluated_at DEFAULT SYSUTCDATETIME(),
    created_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_er_created_at DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_er_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_examination_results PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_examination_results_attempt UNIQUE (attempt_id),
    CONSTRAINT CK_er_pass_fail CHECK (pass_fail_status IN (N'PASS', N'FAIL')),
    CONSTRAINT CK_er_proc_status CHECK (proctoring_review_status IN (N'PENDING', N'CLEAR', N'FLAGGED', N'DISQUALIFIED')),
    CONSTRAINT FK_er_attempt FOREIGN KEY (attempt_id) REFERENCES dbo.student_examination_attempts(id) ON DELETE NO ACTION,
    CONSTRAINT FK_er_overridden_by FOREIGN KEY (overridden_by) REFERENCES dbo.users(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_er_pass_fail ON dbo.examination_results(pass_fail_status);
GO

-- ============================================================================
-- SECTION 4: SECURITY AND PROCTORING (Tables 19 - 22)
-- ============================================================================

-- 19. examination_security_settings
CREATE TABLE dbo.examination_security_settings (
    id                          INT IDENTITY(1,1) NOT NULL,
    exam_id                     INT NOT NULL,
    require_fullscreen          BIT              NOT NULL CONSTRAINT DF_ess_fullscreen DEFAULT 1,
    max_tab_switch_violations   INT              NOT NULL CONSTRAINT DF_ess_max_tab DEFAULT 3,
    enable_tab_switch_warning   BIT              NOT NULL CONSTRAINT DF_ess_tab_warn DEFAULT 1,
    auto_submit_on_violation    BIT              NOT NULL CONSTRAINT DF_ess_auto_sub DEFAULT 1,
    restrict_copy_paste         BIT              NOT NULL CONSTRAINT DF_ess_copy_paste DEFAULT 1,
    restrict_right_click        BIT              NOT NULL CONSTRAINT DF_ess_right_click DEFAULT 1,
    enable_webcam_monitoring    BIT              NOT NULL CONSTRAINT DF_ess_webcam DEFAULT 0,
    enable_screen_monitoring    BIT              NOT NULL CONSTRAINT DF_ess_screen DEFAULT 0,
    allow_mobile_exam           BIT              NOT NULL CONSTRAINT DF_ess_mobile DEFAULT 0,
    require_secure_browser      BIT              NOT NULL CONSTRAINT DF_ess_seb DEFAULT 0,
    single_session_only         BIT              NOT NULL CONSTRAINT DF_ess_single_sess DEFAULT 1,
    created_at                  DATETIME2(3)     NOT NULL CONSTRAINT DF_ess_created_at DEFAULT SYSUTCDATETIME(),
    updated_at                  DATETIME2(3)     NOT NULL CONSTRAINT DF_ess_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_examination_security_settings PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_ess_exam_id UNIQUE (exam_id),
    CONSTRAINT CK_ess_max_tab CHECK (max_tab_switch_violations >= 0),
    CONSTRAINT FK_ess_exam FOREIGN KEY (exam_id) REFERENCES dbo.examinations(id) ON DELETE CASCADE
);
GO

-- 20. examination_activity_logs
CREATE TABLE dbo.examination_activity_logs (
    id              INT IDENTITY(1,1) NOT NULL,
    attempt_id      INT NOT NULL,
    event_type      NVARCHAR(60)     NOT NULL,
    severity        NVARCHAR(20)     NOT NULL CONSTRAINT DF_eal_severity DEFAULT N'WARNING',
    details_json    NVARCHAR(MAX)    NULL,
    occurred_at     DATETIME2(3)     NOT NULL CONSTRAINT DF_eal_occurred_at DEFAULT SYSUTCDATETIME(),
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_eal_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_eal_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_examination_activity_logs PRIMARY KEY CLUSTERED (id),
    CONSTRAINT CK_eal_severity CHECK (severity IN (N'INFO', N'WARNING', N'CRITICAL')),
    CONSTRAINT FK_eal_attempt FOREIGN KEY (attempt_id) REFERENCES dbo.student_examination_attempts(id) ON DELETE CASCADE
);
GO
CREATE NONCLUSTERED INDEX IX_eal_attempt_occurred ON dbo.examination_activity_logs(attempt_id, occurred_at);
GO

-- 21. proctoring_sessions
CREATE TABLE dbo.proctoring_sessions (
    id                  INT IDENTITY(1,1) NOT NULL,
    attempt_id          INT NOT NULL,
    consent_given       BIT              NOT NULL CONSTRAINT DF_ps_consent DEFAULT 0,
    webcam_verified     BIT              NOT NULL CONSTRAINT DF_ps_webcam DEFAULT 0,
    baseline_photo_url  NVARCHAR(500)    NULL,
    risk_score          INT              NOT NULL CONSTRAINT DF_ps_risk DEFAULT 0,
    status              NVARCHAR(30)     NOT NULL CONSTRAINT DF_ps_status DEFAULT N'ACTIVE',
    started_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_ps_started_at DEFAULT SYSUTCDATETIME(),
    ended_at            DATETIME2(3)     NULL,
    created_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_ps_created_at DEFAULT SYSUTCDATETIME(),
    updated_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_ps_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_proctoring_sessions PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_proctoring_sessions_attempt UNIQUE (attempt_id),
    CONSTRAINT CK_ps_status CHECK (status IN (N'ACTIVE', N'COMPLETED', N'FLAGGED', N'TERMINATED')),
    CONSTRAINT FK_ps_attempt FOREIGN KEY (attempt_id) REFERENCES dbo.student_examination_attempts(id) ON DELETE CASCADE
);
GO

-- 22. proctoring_events
CREATE TABLE dbo.proctoring_events (
    id                      INT IDENTITY(1,1) NOT NULL,
    proctoring_session_id   INT NOT NULL,
    event_type              NVARCHAR(60)     NOT NULL,
    face_count              INT              NULL,
    confidence_score        DECIMAL(5,2)     NULL,
    snapshot_url            NVARCHAR(500)    NULL,
    metadata_json           NVARCHAR(MAX)    NULL,
    captured_at             DATETIME2(3)     NOT NULL CONSTRAINT DF_pe_captured_at DEFAULT SYSUTCDATETIME(),
    created_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_pe_created_at DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_pe_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_proctoring_events PRIMARY KEY CLUSTERED (id),
    CONSTRAINT FK_pe_session FOREIGN KEY (proctoring_session_id) REFERENCES dbo.proctoring_sessions(id) ON DELETE CASCADE
);
GO
CREATE NONCLUSTERED INDEX IX_pe_session_captured ON dbo.proctoring_events(proctoring_session_id, captured_at);
GO

-- ============================================================================
-- SECTION 5: INTERVIEW MANAGEMENT (Tables 23 - 27)
-- ============================================================================

-- 23. interview_rounds
CREATE TABLE dbo.interview_rounds (
    id              INT IDENTITY(1,1) NOT NULL,
    drive_id        INT NOT NULL,
    round_name      NVARCHAR(150)    NOT NULL,
    round_order     INT              NOT NULL,
    interview_type  NVARCHAR(30)     NOT NULL,
    description     NVARCHAR(MAX)    NULL,
    is_active       BIT              NOT NULL CONSTRAINT DF_ir_is_active DEFAULT 1,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_ir_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_ir_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_interview_rounds PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_ir_drive_order UNIQUE (drive_id, round_order),
    CONSTRAINT CK_ir_type CHECK (interview_type IN (N'TECHNICAL', N'HR', N'MANAGERIAL', N'FINAL')),
    CONSTRAINT FK_ir_drive FOREIGN KEY (drive_id) REFERENCES dbo.campus_drives(id) ON DELETE NO ACTION
);
GO

-- 24. interview_schedules
CREATE TABLE dbo.interview_schedules (
    id                      INT IDENTITY(1,1) NOT NULL,
    round_id                INT NOT NULL,
    student_id              INT NOT NULL,
    scheduled_start         DATETIME2(3)     NOT NULL,
    scheduled_end           DATETIME2(3)     NOT NULL,
    mode                    NVARCHAR(30)     NOT NULL CONSTRAINT DF_is_mode DEFAULT N'IN_PERSON',
    meeting_link_or_room    NVARCHAR(500)    NULL,
    student_instructions    NVARCHAR(MAX)    NULL,
    is_published_to_student BIT              NOT NULL CONSTRAINT DF_is_published DEFAULT 0,
    status                  NVARCHAR(30)     NOT NULL CONSTRAINT DF_is_status DEFAULT N'SCHEDULED',
    created_by              INT NOT NULL,
    created_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_is_created_at DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_is_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_interview_schedules PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_is_round_student UNIQUE (round_id, student_id),
    CONSTRAINT CK_is_time CHECK (scheduled_end > scheduled_start),
    CONSTRAINT CK_is_mode CHECK (mode IN (N'IN_PERSON', N'ONLINE', N'HYBRID')),
    CONSTRAINT CK_is_status CHECK (status IN (N'SCHEDULED', N'IN_PROGRESS', N'COMPLETED', N'CANCELLED', N'NO_SHOW')),
    CONSTRAINT FK_is_round FOREIGN KEY (round_id) REFERENCES dbo.interview_rounds(id) ON DELETE NO ACTION,
    CONSTRAINT FK_is_student FOREIGN KEY (student_id) REFERENCES dbo.students(id) ON DELETE NO ACTION,
    CONSTRAINT FK_is_created_by FOREIGN KEY (created_by) REFERENCES dbo.users(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_is_student_published ON dbo.interview_schedules(student_id, is_published_to_student);
GO

-- 25. interviewers
CREATE TABLE dbo.interviewers (
    id              INT IDENTITY(1,1) NOT NULL,
    user_id         INT NOT NULL,
    designation     NVARCHAR(120)    NOT NULL,
    expertise_areas NVARCHAR(500)    NULL,
    is_available    BIT              NOT NULL CONSTRAINT DF_interviewers_avail DEFAULT 1,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_interviewers_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_interviewers_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_interviewers PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_interviewers_user_id UNIQUE (user_id),
    CONSTRAINT FK_interviewers_user FOREIGN KEY (user_id) REFERENCES dbo.users(id) ON DELETE NO ACTION
);
GO

-- 26. interview_evaluations (Confidential to HR / Admin / Assigned Interviewer)
CREATE TABLE dbo.interview_evaluations (
    id                      INT IDENTITY(1,1) NOT NULL,
    schedule_id             INT NOT NULL,
    interviewer_id          INT NOT NULL,
    technical_score         DECIMAL(5,2)     NOT NULL,
    communication_score     DECIMAL(5,2)     NOT NULL,
    problem_solving_score   DECIMAL(5,2)     NOT NULL,
    overall_score           DECIMAL(5,2)     NOT NULL,
    decision                NVARCHAR(30)     NOT NULL,
    internal_remarks        NVARCHAR(MAX)    NULL,
    submitted_at            DATETIME2(3)     NOT NULL CONSTRAINT DF_ie_submitted_at DEFAULT SYSUTCDATETIME(),
    created_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_ie_created_at DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(3)     NOT NULL CONSTRAINT DF_ie_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_interview_evaluations PRIMARY KEY CLUSTERED (id),
    CONSTRAINT UQ_ie_schedule_interviewer UNIQUE (schedule_id, interviewer_id),
    CONSTRAINT CK_ie_scores CHECK (
        technical_score BETWEEN 0 AND 100 AND
        communication_score BETWEEN 0 AND 100 AND
        problem_solving_score BETWEEN 0 AND 100 AND
        overall_score BETWEEN 0 AND 100
    ),
    CONSTRAINT CK_ie_decision CHECK (decision IN (N'PENDING', N'SELECTED', N'REJECTED', N'ON_HOLD', N'NEXT_ROUND')),
    CONSTRAINT FK_ie_schedule FOREIGN KEY (schedule_id) REFERENCES dbo.interview_schedules(id) ON DELETE NO ACTION,
    CONSTRAINT FK_ie_interviewer FOREIGN KEY (interviewer_id) REFERENCES dbo.interviewers(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_ie_interviewer_id ON dbo.interview_evaluations(interviewer_id);
CREATE NONCLUSTERED INDEX IX_ie_decision ON dbo.interview_evaluations(decision);
GO

-- 27. interview_feedback (Detailed question/topic level remarks per evaluation)
CREATE TABLE dbo.interview_feedback (
    id              INT IDENTITY(1,1) NOT NULL,
    evaluation_id   INT NOT NULL,
    topic_or_question NVARCHAR(500)  NOT NULL,
    score           DECIMAL(5,2)     NULL,
    remarks         NVARCHAR(MAX)    NULL,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_if_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_if_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_interview_feedback PRIMARY KEY CLUSTERED (id),
    CONSTRAINT FK_if_evaluation FOREIGN KEY (evaluation_id) REFERENCES dbo.interview_evaluations(id) ON DELETE CASCADE
);
GO

-- ============================================================================
-- SECTION 6: REPORTING AND AUDITING (Tables 28 - 29)
-- ============================================================================

-- 28. audit_logs
CREATE TABLE dbo.audit_logs (
    id              INT IDENTITY(1,1) NOT NULL,
    user_id         INT NULL,
    action          NVARCHAR(100)    NOT NULL,
    entity_type     NVARCHAR(100)    NOT NULL,
    entity_id       NVARCHAR(100)    NULL,
    old_values_json NVARCHAR(MAX)    NULL,
    new_values_json NVARCHAR(MAX)    NULL,
    ip_address      NVARCHAR(64)     NULL,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_al_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_al_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_audit_logs PRIMARY KEY CLUSTERED (id),
    CONSTRAINT FK_al_user FOREIGN KEY (user_id) REFERENCES dbo.users(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_audit_logs_created ON dbo.audit_logs(created_at DESC);
CREATE NONCLUSTERED INDEX IX_audit_logs_entity ON dbo.audit_logs(entity_type, entity_id);
GO

-- 29. report_exports
CREATE TABLE dbo.report_exports (
    id              INT IDENTITY(1,1) NOT NULL,
    exported_by     INT NOT NULL,
    drive_id        INT NULL,
    exam_id         INT NULL,
    report_type     NVARCHAR(60)     NOT NULL,
    filters_json    NVARCHAR(MAX)    NULL,
    file_name       NVARCHAR(255)    NOT NULL,
    row_count       INT              NOT NULL CONSTRAINT DF_re_row_count DEFAULT 0,
    created_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_re_created_at DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(3)     NOT NULL CONSTRAINT DF_re_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_report_exports PRIMARY KEY CLUSTERED (id),
    CONSTRAINT FK_re_exported_by FOREIGN KEY (exported_by) REFERENCES dbo.users(id) ON DELETE NO ACTION,
    CONSTRAINT FK_re_drive FOREIGN KEY (drive_id) REFERENCES dbo.campus_drives(id) ON DELETE NO ACTION,
    CONSTRAINT FK_re_exam FOREIGN KEY (exam_id) REFERENCES dbo.examinations(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_report_exports_created ON dbo.report_exports(created_at DESC);
GO

-- Archived examination paper versions; files remain in the persistent backend uploads volume.
CREATE TABLE dbo.examination_paper_versions (
    id                  INT IDENTITY(1,1) NOT NULL,
    exam_id             INT NOT NULL,
    file_name           NVARCHAR(255)    NOT NULL,
    stored_file_name    NVARCHAR(255)    NOT NULL,
    is_current          BIT              NOT NULL CONSTRAINT DF_exam_paper_versions_current DEFAULT 1,
    created_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_exam_paper_versions_created DEFAULT SYSUTCDATETIME(),
    updated_at          DATETIME2(3)     NOT NULL CONSTRAINT DF_exam_paper_versions_updated DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_examination_paper_versions PRIMARY KEY CLUSTERED (id),
    CONSTRAINT FK_exam_paper_versions_exam FOREIGN KEY (exam_id)
        REFERENCES dbo.examinations(id) ON DELETE NO ACTION
);
GO
CREATE NONCLUSTERED INDEX IX_exam_paper_versions_exam
    ON dbo.examination_paper_versions(exam_id, is_current);
GO
