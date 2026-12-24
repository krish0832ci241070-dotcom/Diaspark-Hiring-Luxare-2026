-- Add stable numeric display numbers without changing UUID primary or foreign keys.
SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF NOT EXISTS (
    SELECT 1
    FROM (VALUES
        (N'roles'), (N'permissions'), (N'role_permissions'), (N'users'),
        (N'user_sessions'), (N'colleges'), (N'students'),
        (N'student_profile_change_requests'), (N'campus_drives'),
        (N'drive_colleges'), (N'student_drive_registrations'),
        (N'examinations'), (N'examination_paper_versions'),
        (N'examination_categories'), (N'questions'), (N'question_options'),
        (N'examination_question_rules'), (N'exam_paper_answer_keys'),
        (N'student_paper_answers'), (N'student_examination_assignments'),
        (N'student_examination_attempts'), (N'attempt_questions'),
        (N'student_answers'), (N'examination_results'), (N'exam_examiners'),
        (N'examination_security_settings'), (N'examination_activity_logs'),
        (N'proctoring_sessions'), (N'proctoring_events'),
        (N'exam_attempt_sessions'), (N'candidate_exam_restrictions'),
        (N'interview_rounds'), (N'interview_schedules'), (N'interviewers'),
        (N'interview_evaluations'), (N'interview_feedback'), (N'audit_logs'),
        (N'report_exports')
    ) AS expected(table_name)
    WHERE NOT EXISTS (
        SELECT 1
        FROM sys.tables AS t
        JOIN sys.schemas AS s ON s.schema_id = t.schema_id
        JOIN sys.columns AS c ON c.object_id = t.object_id
        WHERE s.name = N'dbo'
          AND t.name = expected.table_name
          AND c.name = N'id'
          AND c.system_type_id = 56
          AND COLUMNPROPERTY(t.object_id, N'id', N'IsIdentity') = 1
    )
)
BEGIN
    COMMIT TRANSACTION;
    PRINT N'All application IDs are already INT IDENTITY; readable-view migration skipped.';
    RETURN;
END;

DECLARE @TableName SYSNAME;
DECLARE @IndexName SYSNAME;
DECLARE @Sql NVARCHAR(MAX);
DECLARE @Message NVARCHAR(2048);
DECLARE @ParentObjectId INT;
DECLARE @ViewTableName SYSNAME;
DECLARE @ViewName SYSNAME;
DECLARE @ForeignKeyId INT;
DECLARE @ReferencedSchema SYSNAME;
DECLARE @ReferencedTable SYSNAME;
DECLARE @ForeignKeyColumn SYSNAME;
DECLARE @ForeignKeyAlias SYSNAME;
DECLARE @JoinCondition NVARCHAR(MAX);
DECLARE @JoinClauses NVARCHAR(MAX);
DECLARE @OtherColumns NVARCHAR(MAX);
DECLARE @SelectColumns NVARCHAR(MAX);
DECLARE @ViewSql NVARCHAR(MAX);

IF OBJECT_ID(N'dbo.exam_examiners', N'U') IS NULL
BEGIN
    IF EXISTS (
        SELECT 1
        FROM sys.columns
        WHERE object_id = OBJECT_ID(N'dbo.examinations', N'U')
          AND name = N'id'
          AND system_type_id = 56
    )
    BEGIN
        CREATE TABLE dbo.exam_examiners (
            id INT IDENTITY(1,1) NOT NULL,
            exam_id INT NOT NULL,
            user_id INT NOT NULL,
            assigned_by INT NULL,
            created_at DATETIME2(3) NOT NULL CONSTRAINT DF_exam_examiners_created_at DEFAULT SYSUTCDATETIME(),
            updated_at DATETIME2(3) NOT NULL CONSTRAINT DF_exam_examiners_updated_at DEFAULT SYSUTCDATETIME(),
            CONSTRAINT PK_exam_examiners PRIMARY KEY CLUSTERED (id),
            CONSTRAINT UQ_exam_examiners_pair UNIQUE (exam_id, user_id),
            CONSTRAINT FK_exam_examiners_exam FOREIGN KEY (exam_id)
                REFERENCES dbo.examinations(id) ON DELETE CASCADE,
            CONSTRAINT FK_exam_examiners_user FOREIGN KEY (user_id)
                REFERENCES dbo.users(id) ON DELETE CASCADE,
            CONSTRAINT FK_exam_examiners_assigned_by FOREIGN KEY (assigned_by)
                REFERENCES dbo.users(id) ON DELETE NO ACTION
        );
    END
    ELSE
    BEGIN
        CREATE TABLE dbo.exam_examiners (
            id UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_exam_examiners_id DEFAULT NEWSEQUENTIALID(),
            exam_id UNIQUEIDENTIFIER NOT NULL,
            user_id UNIQUEIDENTIFIER NOT NULL,
            assigned_by UNIQUEIDENTIFIER NULL,
            created_at DATETIME2(3) NOT NULL CONSTRAINT DF_exam_examiners_created_at DEFAULT SYSUTCDATETIME(),
            updated_at DATETIME2(3) NOT NULL CONSTRAINT DF_exam_examiners_updated_at DEFAULT SYSUTCDATETIME(),
            CONSTRAINT PK_exam_examiners PRIMARY KEY CLUSTERED (id),
            CONSTRAINT UQ_exam_examiners_pair UNIQUE (exam_id, user_id),
            CONSTRAINT FK_exam_examiners_exam FOREIGN KEY (exam_id)
                REFERENCES dbo.examinations(id) ON DELETE CASCADE,
            CONSTRAINT FK_exam_examiners_user FOREIGN KEY (user_id)
                REFERENCES dbo.users(id) ON DELETE CASCADE,
            CONSTRAINT FK_exam_examiners_assigned_by FOREIGN KEY (assigned_by)
                REFERENCES dbo.users(id) ON DELETE NO ACTION
        );
    END;
END;

DECLARE application_tables CURSOR LOCAL FAST_FORWARD FOR
    SELECT table_name
    FROM (VALUES
        (N'roles'),
        (N'permissions'),
        (N'role_permissions'),
        (N'users'),
        (N'user_sessions'),
        (N'colleges'),
        (N'students'),
        (N'student_profile_change_requests'),
        (N'campus_drives'),
        (N'drive_colleges'),
        (N'student_drive_registrations'),
        (N'examinations'),
        (N'examination_paper_versions'),
        (N'examination_categories'),
        (N'questions'),
        (N'question_options'),
        (N'examination_question_rules'),
        (N'exam_paper_answer_keys'),
        (N'student_paper_answers'),
        (N'student_examination_assignments'),
        (N'student_examination_attempts'),
        (N'attempt_questions'),
        (N'student_answers'),
        (N'examination_results'),
        (N'exam_examiners'),
        (N'examination_security_settings'),
        (N'examination_activity_logs'),
        (N'proctoring_sessions'),
        (N'proctoring_events'),
        (N'exam_attempt_sessions'),
        (N'candidate_exam_restrictions'),
        (N'interview_rounds'),
        (N'interview_schedules'),
        (N'interviewers'),
        (N'interview_evaluations'),
        (N'interview_feedback'),
        (N'audit_logs'),
        (N'report_exports')
    ) AS expected(table_name);

DECLARE readable_tables CURSOR LOCAL FAST_FORWARD FOR
    SELECT t.object_id, t.name
    FROM sys.tables AS t
    JOIN sys.schemas AS s ON s.schema_id = t.schema_id
    WHERE s.name = N'dbo'
      AND EXISTS (
          SELECT 1
          FROM sys.columns AS c
          WHERE c.object_id = t.object_id
            AND c.name = N'display_serial'
      )
    ORDER BY t.name;

DECLARE table_foreign_keys CURSOR LOCAL FAST_FORWARD FOR
    SELECT fk.object_id, rs.name, rt.name, first_column.name
    FROM sys.foreign_keys AS fk
    JOIN sys.tables AS rt ON rt.object_id = fk.referenced_object_id
    JOIN sys.schemas AS rs ON rs.schema_id = rt.schema_id
    CROSS APPLY (
        SELECT TOP (1) pc.name
        FROM sys.foreign_key_columns AS fkc
        JOIN sys.columns AS pc
            ON pc.object_id = fkc.parent_object_id
           AND pc.column_id = fkc.parent_column_id
        WHERE fkc.constraint_object_id = fk.object_id
        ORDER BY fkc.constraint_column_id
    ) AS first_column
    WHERE fk.parent_object_id = @ParentObjectId
    ORDER BY fk.object_id;

OPEN application_tables;
FETCH NEXT FROM application_tables INTO @TableName;

WHILE @@FETCH_STATUS = 0
BEGIN
    IF OBJECT_ID(N'dbo.' + @TableName, N'U') IS NULL
    BEGIN
        SET @Message = N'Required application table dbo.' + QUOTENAME(@TableName) + N' is missing.';
        THROW 51000, @Message, 1;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.columns
        WHERE object_id = OBJECT_ID(N'dbo.' + @TableName, N'U')
          AND name = N'display_serial'
    )
    BEGIN
        SET @Sql = N'ALTER TABLE dbo.' + QUOTENAME(@TableName)
                 + N' ADD display_serial INT IDENTITY(1,1) NOT NULL;';
        EXEC sys.sp_executesql @Sql;
    END
    ELSE IF COLUMNPROPERTY(
        OBJECT_ID(N'dbo.' + @TableName, N'U'),
        N'display_serial',
        N'IsIdentity'
    ) <> 1
    BEGIN
        SET @Message = N'dbo.' + QUOTENAME(@TableName)
                     + N'.display_serial exists but is not an IDENTITY column.';
        THROW 51001, @Message, 1;
    END;

    SET @IndexName = N'UX_' + @TableName + N'_display_serial';
    IF NOT EXISTS (
        SELECT 1
        FROM sys.indexes
        WHERE object_id = OBJECT_ID(N'dbo.' + @TableName, N'U')
          AND name = @IndexName
    )
    BEGIN
        SET @Sql = N'CREATE UNIQUE INDEX ' + QUOTENAME(@IndexName)
                 + N' ON dbo.' + QUOTENAME(@TableName) + N'(display_serial);';
        EXEC sys.sp_executesql @Sql;
    END;

    FETCH NEXT FROM application_tables INTO @TableName;
END;

CLOSE application_tables;
DEALLOCATE application_tables;

OPEN readable_tables;
FETCH NEXT FROM readable_tables INTO @ParentObjectId, @ViewTableName;

WHILE @@FETCH_STATUS = 0
BEGIN
    SET @ViewName = N'vw_readable_' + @ViewTableName;
    SET @SelectColumns = N't.display_serial AS id';
    SET @JoinClauses = N'';

    OPEN table_foreign_keys;
    FETCH NEXT FROM table_foreign_keys
        INTO @ForeignKeyId, @ReferencedSchema, @ReferencedTable, @ForeignKeyColumn;

    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @ForeignKeyAlias = N'f' + CONVERT(NVARCHAR(10), @ForeignKeyId);
        SET @JoinCondition = STUFF((
            SELECT N' AND t.' + QUOTENAME(pc.name)
                 + N' = ' + QUOTENAME(@ForeignKeyAlias) + N'.' + QUOTENAME(rc.name)
            FROM sys.foreign_key_columns AS fkc
            JOIN sys.columns AS pc
                ON pc.object_id = fkc.parent_object_id
               AND pc.column_id = fkc.parent_column_id
            JOIN sys.columns AS rc
                ON rc.object_id = fkc.referenced_object_id
               AND rc.column_id = fkc.referenced_column_id
            WHERE fkc.constraint_object_id = @ForeignKeyId
            ORDER BY fkc.constraint_column_id
            FOR XML PATH(''), TYPE
        ).value('.', 'NVARCHAR(MAX)'), 1, 5, N'');

        SET @SelectColumns = @SelectColumns + N', '
            + QUOTENAME(@ForeignKeyAlias) + N'.display_serial AS '
            + QUOTENAME(@ForeignKeyColumn);
        SET @JoinClauses = @JoinClauses + N' LEFT JOIN '
            + QUOTENAME(@ReferencedSchema) + N'.' + QUOTENAME(@ReferencedTable)
            + N' AS ' + QUOTENAME(@ForeignKeyAlias) + N' ON ' + @JoinCondition;

        FETCH NEXT FROM table_foreign_keys
            INTO @ForeignKeyId, @ReferencedSchema, @ReferencedTable, @ForeignKeyColumn;
    END;

    CLOSE table_foreign_keys;

    SET @OtherColumns = STUFF((
        SELECT N', t.' + QUOTENAME(c.name)
        FROM sys.columns AS c
        WHERE c.object_id = @ParentObjectId
          AND c.name <> N'display_serial'
          AND c.system_type_id <> 36
        ORDER BY c.column_id
        FOR XML PATH(''), TYPE
    ).value('.', 'NVARCHAR(MAX)'), 1, 2, N'');

    IF @OtherColumns IS NOT NULL
        SET @SelectColumns = @SelectColumns + N', ' + @OtherColumns;

    SET @ViewSql = N'CREATE OR ALTER VIEW dbo.' + QUOTENAME(@ViewName)
        + N' AS SELECT ' + @SelectColumns
        + N' FROM dbo.' + QUOTENAME(@ViewTableName) + N' AS t'
        + @JoinClauses + N';';
    EXEC sys.sp_executesql @ViewSql;

    FETCH NEXT FROM readable_tables INTO @ParentObjectId, @ViewTableName;
END;

CLOSE readable_tables;
DEALLOCATE readable_tables;
DEALLOCATE table_foreign_keys;

COMMIT TRANSACTION;
