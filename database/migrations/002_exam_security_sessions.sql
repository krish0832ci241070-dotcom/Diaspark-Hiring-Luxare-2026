-- Additive migration for backend-enforced examination sessions and reviewable restrictions.
SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF COL_LENGTH(N'dbo.examination_security_settings', N'warning_threshold') IS NULL
BEGIN
    ALTER TABLE dbo.examination_security_settings
        ADD warning_threshold INT NOT NULL
            CONSTRAINT DF_examination_security_settings_warning_threshold DEFAULT (2);
END;

IF COL_LENGTH(N'dbo.examination_security_settings', N'enable_proctoring') IS NULL
BEGIN
    ALTER TABLE dbo.examination_security_settings
        ADD enable_proctoring BIT NOT NULL
            CONSTRAINT DF_examination_security_settings_enable_proctoring DEFAULT (1);
END;

IF COL_LENGTH(N'dbo.examination_security_settings', N'violation_action') IS NULL
BEGIN
    ALTER TABLE dbo.examination_security_settings
        ADD violation_action VARCHAR(20) NOT NULL
            CONSTRAINT DF_examination_security_settings_violation_action DEFAULT ('UNDER_REVIEW');
END;

IF COL_LENGTH(N'dbo.examination_security_settings', N'require_microphone') IS NULL
BEGIN
    ALTER TABLE dbo.examination_security_settings
        ADD require_microphone BIT NOT NULL
            CONSTRAINT DF_examination_security_settings_require_microphone DEFAULT (0);
END;

IF COL_LENGTH(N'dbo.examination_security_settings', N'enable_multiple_face_detection') IS NULL
BEGIN
    ALTER TABLE dbo.examination_security_settings
        ADD enable_multiple_face_detection BIT NOT NULL
            CONSTRAINT DF_examination_security_settings_multiple_face_detection DEFAULT (1);
END;

IF COL_LENGTH(N'dbo.examination_security_settings', N'session_idle_timeout_seconds') IS NULL
BEGIN
    ALTER TABLE dbo.examination_security_settings
        ADD session_idle_timeout_seconds INT NOT NULL
            CONSTRAINT DF_examination_security_settings_idle_timeout DEFAULT (300);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.check_constraints
    WHERE name = N'CK_examination_security_settings_violation_action'
)
BEGIN
    ALTER TABLE dbo.examination_security_settings
        ADD CONSTRAINT CK_examination_security_settings_violation_action
            CHECK (violation_action IN ('UNDER_REVIEW', 'DISQUALIFY'));
END;

IF OBJECT_ID(N'dbo.exam_attempt_sessions', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.exam_attempt_sessions (
        id INT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_exam_attempt_sessions PRIMARY KEY,
        attempt_id INT NOT NULL,
        student_id INT NOT NULL,
        token_hash CHAR(64) NOT NULL,
        last_heartbeat_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_exam_attempt_sessions_heartbeat DEFAULT SYSUTCDATETIME(),
        is_active BIT NOT NULL
            CONSTRAINT DF_exam_attempt_sessions_active DEFAULT (1),
        revoked_at DATETIME2(3) NULL,
        created_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_exam_attempt_sessions_created DEFAULT SYSUTCDATETIME(),
        updated_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_exam_attempt_sessions_updated DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_exam_attempt_sessions_attempt
            FOREIGN KEY (attempt_id) REFERENCES dbo.student_examination_attempts(id),
        CONSTRAINT FK_exam_attempt_sessions_student
            FOREIGN KEY (student_id) REFERENCES dbo.students(id),
        CONSTRAINT UQ_exam_attempt_sessions_attempt UNIQUE (attempt_id)
    );
END;

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'UX_exam_attempt_sessions_active_student'
      AND object_id = OBJECT_ID(N'dbo.exam_attempt_sessions')
)
BEGIN
    CREATE UNIQUE INDEX UX_exam_attempt_sessions_active_student
        ON dbo.exam_attempt_sessions(student_id)
        WHERE is_active = 1;
END;

IF OBJECT_ID(N'dbo.candidate_exam_restrictions', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.candidate_exam_restrictions (
        id INT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_candidate_exam_restrictions PRIMARY KEY,
        student_id INT NOT NULL,
        exam_id INT NOT NULL,
        attempt_id INT NOT NULL,
        restriction_reason NVARCHAR(500) NOT NULL,
        restriction_status VARCHAR(30) NOT NULL,
        is_active BIT NOT NULL
            CONSTRAINT DF_candidate_exam_restrictions_active DEFAULT (1),
        restricted_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_candidate_exam_restrictions_restricted DEFAULT SYSUTCDATETIME(),
        reviewed_by INT NULL,
        reviewed_at DATETIME2(3) NULL,
        review_note NVARCHAR(500) NULL,
        created_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_candidate_exam_restrictions_created DEFAULT SYSUTCDATETIME(),
        updated_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_candidate_exam_restrictions_updated DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_candidate_exam_restrictions_student
            FOREIGN KEY (student_id) REFERENCES dbo.students(id),
        CONSTRAINT FK_candidate_exam_restrictions_exam
            FOREIGN KEY (exam_id) REFERENCES dbo.examinations(id),
        CONSTRAINT FK_candidate_exam_restrictions_attempt
            FOREIGN KEY (attempt_id) REFERENCES dbo.student_examination_attempts(id),
        CONSTRAINT FK_candidate_exam_restrictions_reviewer
            FOREIGN KEY (reviewed_by) REFERENCES dbo.users(id),
        CONSTRAINT CK_candidate_exam_restrictions_status
            CHECK (restriction_status IN ('PENDING_REVIEW', 'DISQUALIFIED', 'RELEASED'))
    );
END;

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'UX_candidate_exam_restrictions_active'
      AND object_id = OBJECT_ID(N'dbo.candidate_exam_restrictions')
)
BEGIN
    CREATE UNIQUE INDEX UX_candidate_exam_restrictions_active
        ON dbo.candidate_exam_restrictions(student_id, exam_id)
        WHERE is_active = 1;
END;

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_candidate_exam_restrictions_status'
      AND object_id = OBJECT_ID(N'dbo.candidate_exam_restrictions')
)
BEGIN
    CREATE INDEX IX_candidate_exam_restrictions_status
        ON dbo.candidate_exam_restrictions(is_active, restriction_status, restricted_at DESC);
END;

IF COL_LENGTH(N'dbo.examination_activity_logs', N'admin_review_status') IS NULL
BEGIN
    ALTER TABLE dbo.examination_activity_logs
        ADD admin_review_status VARCHAR(20) NOT NULL
            CONSTRAINT DF_examination_activity_logs_review_status DEFAULT ('PENDING');
END;

IF COL_LENGTH(N'dbo.examination_activity_logs', N'client_event_id') IS NULL
BEGIN
    ALTER TABLE dbo.examination_activity_logs
        ADD client_event_id UNIQUEIDENTIFIER NULL;
END;

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'UX_exam_activity_logs_client_event'
      AND object_id = OBJECT_ID(N'dbo.examination_activity_logs')
)
BEGIN
    CREATE UNIQUE INDEX UX_exam_activity_logs_client_event
        ON dbo.examination_activity_logs(attempt_id, client_event_id)
        WHERE client_event_id IS NOT NULL;
END;

COMMIT TRANSACTION;
