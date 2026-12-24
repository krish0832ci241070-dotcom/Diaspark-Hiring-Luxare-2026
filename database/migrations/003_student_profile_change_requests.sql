-- Add admin-reviewed student profile updates without changing existing candidate records.
SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF OBJECT_ID(N'dbo.student_profile_change_requests', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.student_profile_change_requests (
        id INT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_student_profile_change_requests PRIMARY KEY,
        student_id INT NOT NULL,
        proposed_values_json NVARCHAR(MAX) NOT NULL,
        status VARCHAR(20) NOT NULL
            CONSTRAINT DF_student_profile_change_requests_status DEFAULT ('PENDING'),
        reviewed_by INT NULL,
        reviewed_at DATETIME2(3) NULL,
        review_note NVARCHAR(500) NULL,
        created_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_student_profile_change_requests_created DEFAULT SYSUTCDATETIME(),
        updated_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_student_profile_change_requests_updated DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_student_profile_change_requests_student
            FOREIGN KEY (student_id) REFERENCES dbo.students(id) ON DELETE CASCADE,
        CONSTRAINT FK_student_profile_change_requests_reviewer
            FOREIGN KEY (reviewed_by) REFERENCES dbo.users(id),
        CONSTRAINT CK_student_profile_change_requests_status
            CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED'))
    );
END;

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'UX_student_profile_change_requests_pending'
      AND object_id = OBJECT_ID(N'dbo.student_profile_change_requests')
)
BEGIN
    CREATE UNIQUE INDEX UX_student_profile_change_requests_pending
        ON dbo.student_profile_change_requests(student_id)
        WHERE status = 'PENDING';
END;

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_student_profile_change_requests_status'
      AND object_id = OBJECT_ID(N'dbo.student_profile_change_requests')
)
BEGIN
    CREATE INDEX IX_student_profile_change_requests_status
        ON dbo.student_profile_change_requests(status, created_at);
END;

COMMIT TRANSACTION;
