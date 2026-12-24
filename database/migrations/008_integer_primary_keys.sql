-- Remap application UUID primary/foreign keys to per-table INT IDENTITY keys.
-- Back up the database first. This migration preserves rows but invalidates UUID-based IDs and sessions.
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @ExpectedTables TABLE (table_name SYSNAME PRIMARY KEY);
    INSERT INTO @ExpectedTables (table_name) VALUES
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
        (N'report_exports');

    CREATE TABLE #Tables (
        object_id INT NOT NULL PRIMARY KEY,
        schema_name SYSNAME NOT NULL,
        table_name SYSNAME NOT NULL
    );
    CREATE TABLE #IdMap (
        table_name SYSNAME NOT NULL,
        old_id UNIQUEIDENTIFIER NOT NULL,
        new_id INT NOT NULL,
        PRIMARY KEY (table_name, old_id)
    );

    INSERT INTO #Tables (object_id, schema_name, table_name)
    SELECT t.object_id, s.name, t.name
    FROM @ExpectedTables AS e
    JOIN sys.tables AS t ON t.name = e.table_name
    JOIN sys.schemas AS s ON s.schema_id = t.schema_id
    WHERE s.name = N'dbo';

    IF NOT EXISTS (SELECT 1 FROM #Tables    )
    BEGIN
        ;THROW 51000, 'No application tables were found in dbo.', 1;
    END;

    IF EXISTS (
        SELECT 1
        FROM #Tables AS t
        LEFT JOIN sys.columns AS c
            ON c.object_id = t.object_id
           AND c.name = N'id'
        WHERE c.column_id IS NULL
           OR c.system_type_id NOT IN (56, 36)
    )
    BEGIN
        ;THROW 51001, 'Application table IDs must be uniformly INT or UNIQUEIDENTIFIER.', 1;
    END;

    IF EXISTS (
        SELECT 1
        FROM #Tables AS t
        JOIN sys.columns AS c ON c.object_id = t.object_id AND c.name = N'id'
        WHERE c.system_type_id = 56
    )
    AND EXISTS (
        SELECT 1
        FROM #Tables AS t
        JOIN sys.columns AS c ON c.object_id = t.object_id AND c.name = N'id'
        WHERE c.system_type_id = 36
    )
    BEGIN
        ;THROW 51002, 'Mixed INT and UUID application IDs found. Resolve the partial migration before continuing.', 1;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM #Tables AS t
        JOIN sys.columns AS c ON c.object_id = t.object_id AND c.name = N'id'
        WHERE c.system_type_id = 36
    )
    BEGIN
        COMMIT TRANSACTION;
        PRINT N'Application primary keys are already integers; migration skipped.';
        RETURN;
    END;

    IF EXISTS (
        SELECT 1
        FROM sys.foreign_keys AS fk
        JOIN #Tables AS parent_table
            ON parent_table.object_id = fk.parent_object_id
        LEFT JOIN #Tables AS referenced_table
            ON referenced_table.object_id = fk.referenced_object_id
        WHERE referenced_table.object_id IS NULL
    )
    BEGIN
        ;THROW 51003, 'An application table references a non-application table. Migrate that dependency first.', 1;
    END;

    IF EXISTS (
        SELECT 1
        FROM sys.foreign_keys AS fk
        JOIN #Tables AS referenced_table
            ON referenced_table.object_id = fk.referenced_object_id
        LEFT JOIN #Tables AS parent_table
            ON parent_table.object_id = fk.parent_object_id
        WHERE parent_table.object_id IS NULL
    )
    BEGIN
        ;THROW 51007, 'An external table references an application ID. Remove or migrate that dependency first.', 1;
    END;

    IF EXISTS (
        SELECT fk.object_id
        FROM sys.foreign_keys AS fk
        JOIN #Tables AS t ON t.object_id = fk.parent_object_id
        JOIN sys.foreign_key_columns AS fkc
            ON fkc.constraint_object_id = fk.object_id
        GROUP BY fk.object_id
        HAVING COUNT(*) > 1
    )
    BEGIN
        ;THROW 51004, 'Composite foreign keys are not supported by this ID migration.', 1;
    END;

    CREATE TABLE #ForeignKeys (
        constraint_object_id INT NOT NULL PRIMARY KEY,
        parent_object_id INT NOT NULL,
        parent_schema SYSNAME NOT NULL,
        parent_table SYSNAME NOT NULL,
        parent_column SYSNAME NOT NULL,
        parent_nullable BIT NOT NULL,
        referenced_object_id INT NOT NULL,
        referenced_schema SYSNAME NOT NULL,
        referenced_table SYSNAME NOT NULL,
        referenced_column SYSNAME NOT NULL,
        constraint_name SYSNAME NOT NULL,
        delete_action_desc NVARCHAR(60) NOT NULL,
        update_action_desc NVARCHAR(60) NOT NULL,
        migration_column SYSNAME NOT NULL
    );

    INSERT INTO #ForeignKeys (
        constraint_object_id, parent_object_id, parent_schema, parent_table,
        parent_column, parent_nullable, referenced_object_id,
        referenced_schema, referenced_table, referenced_column,
        constraint_name, delete_action_desc, update_action_desc,
        migration_column
    )
    SELECT
        fk.object_id,
        fk.parent_object_id,
        ps.name,
        pt.name,
        pc.name,
        pc.is_nullable,
        fk.referenced_object_id,
        rs.name,
        rt.name,
        rc.name,
        fk.name,
        fk.delete_referential_action_desc,
        fk.update_referential_action_desc,
        LEFT(pc.name, 105) + N'__migrate_int'
    FROM sys.foreign_keys AS fk
    JOIN #Tables AS parent_table ON parent_table.object_id = fk.parent_object_id
    JOIN #Tables AS referenced_table ON referenced_table.object_id = fk.referenced_object_id
    JOIN sys.tables AS pt ON pt.object_id = fk.parent_object_id
    JOIN sys.schemas AS ps ON ps.schema_id = pt.schema_id
    JOIN sys.tables AS rt ON rt.object_id = fk.referenced_object_id
    JOIN sys.schemas AS rs ON rs.schema_id = rt.schema_id
    JOIN sys.foreign_key_columns AS fkc ON fkc.constraint_object_id = fk.object_id
    JOIN sys.columns AS pc
        ON pc.object_id = fkc.parent_object_id
       AND pc.column_id = fkc.parent_column_id
    JOIN sys.columns AS rc
        ON rc.object_id = fkc.referenced_object_id
       AND rc.column_id = fkc.referenced_column_id;

    IF EXISTS (
        SELECT 1
        FROM #ForeignKeys AS fk
        JOIN sys.columns AS c
            ON c.object_id = fk.referenced_object_id
           AND c.name = fk.referenced_column
        WHERE fk.referenced_column <> N'id'
           OR c.system_type_id <> 36
    )
    BEGIN
        ;THROW 51005, 'Every application foreign key must reference a UUID id column.', 1;
    END;

    CREATE TABLE #KeyConstraints (
        object_id INT NOT NULL,
        constraint_name SYSNAME NOT NULL,
        constraint_type CHAR(2) NOT NULL,
        index_type_desc NVARCHAR(60) NOT NULL,
        key_columns NVARCHAR(MAX) NOT NULL
    );

    INSERT INTO #KeyConstraints (object_id, constraint_name, constraint_type, index_type_desc, key_columns)
    SELECT
        kc.parent_object_id,
        kc.name,
        kc.type,
        i.type_desc,
        STUFF((
            SELECT N', ' + QUOTENAME(c.name)
            FROM sys.index_columns AS ic
            JOIN sys.columns AS c
                ON c.object_id = ic.object_id
               AND c.column_id = ic.column_id
            WHERE ic.object_id = i.object_id
              AND ic.index_id = i.index_id
              AND ic.key_ordinal > 0
            ORDER BY ic.key_ordinal
            FOR XML PATH(''), TYPE
        ).value('.', 'NVARCHAR(MAX)'), 1, 2, N'')
    FROM sys.key_constraints AS kc
    JOIN #Tables AS t ON t.object_id = kc.parent_object_id
    JOIN sys.indexes AS i
        ON i.object_id = kc.parent_object_id
       AND i.index_id = kc.unique_index_id;

    CREATE TABLE #Indexes (
        object_id INT NOT NULL,
        index_name SYSNAME NOT NULL,
        is_unique BIT NOT NULL,
        type_desc NVARCHAR(60) NOT NULL,
        key_columns NVARCHAR(MAX) NOT NULL,
        included_columns NVARCHAR(MAX) NULL,
        filter_definition NVARCHAR(MAX) NULL,
        uses_display_serial BIT NOT NULL
    );

    INSERT INTO #Indexes (
        object_id, index_name, is_unique, type_desc, key_columns,
        included_columns, filter_definition, uses_display_serial
    )
    SELECT
        i.object_id,
        i.name,
        i.is_unique,
        i.type_desc,
        STUFF((
            SELECT N', ' + QUOTENAME(c.name)
                 + CASE WHEN ic.is_descending_key = 1 THEN N' DESC' ELSE N'' END
            FROM sys.index_columns AS ic
            JOIN sys.columns AS c
                ON c.object_id = ic.object_id
               AND c.column_id = ic.column_id
            WHERE ic.object_id = i.object_id
              AND ic.index_id = i.index_id
              AND ic.key_ordinal > 0
            ORDER BY ic.key_ordinal
            FOR XML PATH(''), TYPE
        ).value('.', 'NVARCHAR(MAX)'), 1, 2, N''),
        STUFF((
            SELECT N', ' + QUOTENAME(c.name)
            FROM sys.index_columns AS ic
            JOIN sys.columns AS c
                ON c.object_id = ic.object_id
               AND c.column_id = ic.column_id
            WHERE ic.object_id = i.object_id
              AND ic.index_id = i.index_id
              AND ic.is_included_column = 1
            ORDER BY ic.index_column_id
            FOR XML PATH(''), TYPE
        ).value('.', 'NVARCHAR(MAX)'), 1, 2, N''),
        i.filter_definition,
        CASE WHEN EXISTS (
            SELECT 1
            FROM sys.index_columns AS ic
            JOIN sys.columns AS c
                ON c.object_id = ic.object_id
               AND c.column_id = ic.column_id
            WHERE ic.object_id = i.object_id
              AND ic.index_id = i.index_id
              AND c.name = N'display_serial'
        ) THEN 1 ELSE 0 END
    FROM sys.indexes AS i
    JOIN #Tables AS t ON t.object_id = i.object_id
    WHERE i.index_id > 0
      AND i.is_primary_key = 0
      AND i.is_unique_constraint = 0
      AND i.type IN (1, 2);

    DECLARE @Sql NVARCHAR(MAX);
    DECLARE @ObjectId INT;
    DECLARE @SchemaName SYSNAME;
    DECLARE @TableName SYSNAME;
    DECLARE @ColumnName SYSNAME;
    DECLARE @MigrationColumn SYSNAME;
    DECLARE @ConstraintName SYSNAME;
    DECLARE @ReferencedSchema SYSNAME;
    DECLARE @ReferencedTable SYSNAME;
    DECLARE @ReferencedColumn SYSNAME;
    DECLARE @Nullable BIT;
    DECLARE @Action NVARCHAR(60);
    DECLARE @ObjectName NVARCHAR(776);

    DECLARE readable_views CURSOR LOCAL FAST_FORWARD FOR
        SELECT s.name, v.name
        FROM sys.views AS v
        JOIN sys.schemas AS s ON s.schema_id = v.schema_id
        WHERE s.name = N'dbo'
          AND v.name LIKE N'vw_readable[_]%';
    OPEN readable_views;
    FETCH NEXT FROM readable_views INTO @SchemaName, @TableName;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'DROP VIEW ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName) + N';';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM readable_views INTO @SchemaName, @TableName;
    END;
    CLOSE readable_views;
    DEALLOCATE readable_views;

    DECLARE foreign_keys CURSOR LOCAL FAST_FORWARD FOR
        SELECT constraint_object_id, parent_schema, parent_table, constraint_name
        FROM #ForeignKeys;
    OPEN foreign_keys;
    FETCH NEXT FROM foreign_keys INTO @ObjectId, @SchemaName, @TableName, @ConstraintName;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' DROP CONSTRAINT ' + QUOTENAME(@ConstraintName) + N';';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM foreign_keys INTO @ObjectId, @SchemaName, @TableName, @ConstraintName;
    END;
    CLOSE foreign_keys;
    DEALLOCATE foreign_keys;

    DECLARE keys_to_drop CURSOR LOCAL FAST_FORWARD FOR
        SELECT kc.object_id, t.schema_name, t.table_name, kc.constraint_name
        FROM #KeyConstraints AS kc
        JOIN #Tables AS t ON t.object_id = kc.object_id;
    OPEN keys_to_drop;
    FETCH NEXT FROM keys_to_drop INTO @ObjectId, @SchemaName, @TableName, @ConstraintName;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' DROP CONSTRAINT ' + QUOTENAME(@ConstraintName) + N';';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM keys_to_drop INTO @ObjectId, @SchemaName, @TableName, @ConstraintName;
    END;
    CLOSE keys_to_drop;
    DEALLOCATE keys_to_drop;

    DECLARE indexes_to_drop CURSOR LOCAL FAST_FORWARD FOR
        SELECT i.object_id, t.schema_name, t.table_name, i.index_name
        FROM #Indexes AS i
        JOIN #Tables AS t ON t.object_id = i.object_id;
    OPEN indexes_to_drop;
    FETCH NEXT FROM indexes_to_drop INTO @ObjectId, @SchemaName, @TableName, @ConstraintName;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'DROP INDEX ' + QUOTENAME(@ConstraintName) + N' ON '
                 + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName) + N';';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM indexes_to_drop INTO @ObjectId, @SchemaName, @TableName, @ConstraintName;
    END;
    CLOSE indexes_to_drop;
    DEALLOCATE indexes_to_drop;

    DECLARE defaults_to_drop CURSOR LOCAL FAST_FORWARD FOR
        SELECT dc.parent_object_id, s.name, t.table_name, dc.name
        FROM sys.default_constraints AS dc
        JOIN #Tables AS t ON t.object_id = dc.parent_object_id
        JOIN sys.schemas AS s ON s.name = t.schema_name
        JOIN sys.columns AS c
            ON c.object_id = dc.parent_object_id
           AND c.column_id = dc.parent_column_id
        WHERE c.name = N'id'
           OR c.name = N'display_serial'
           OR EXISTS (
                SELECT 1
                FROM #ForeignKeys AS fk
                WHERE fk.parent_object_id = dc.parent_object_id
                  AND fk.parent_column = c.name
           );
    OPEN defaults_to_drop;
    FETCH NEXT FROM defaults_to_drop INTO @ObjectId, @SchemaName, @TableName, @ConstraintName;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' DROP CONSTRAINT ' + QUOTENAME(@ConstraintName) + N';';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM defaults_to_drop INTO @ObjectId, @SchemaName, @TableName, @ConstraintName;
    END;
    CLOSE defaults_to_drop;
    DEALLOCATE defaults_to_drop;

    DECLARE tables_to_add_id CURSOR LOCAL FAST_FORWARD FOR
        SELECT object_id, schema_name, table_name FROM #Tables;
    OPEN tables_to_add_id;
    FETCH NEXT FROM tables_to_add_id INTO @ObjectId, @SchemaName, @TableName;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        IF COL_LENGTH(QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName), N'display_serial') IS NOT NULL
        BEGIN
            SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                     + N' DROP COLUMN display_serial;';
            EXEC sys.sp_executesql @Sql;
        END;

        SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' ADD __migrate_int_id INT IDENTITY(1,1) NOT NULL;';
        EXEC sys.sp_executesql @Sql;
        SET @Sql = N'INSERT INTO #IdMap (table_name, old_id, new_id)'
                 + N' SELECT N''' + REPLACE(@TableName, N'''', N'''''') + N''', id, __migrate_int_id'
                 + N' FROM ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName) + N';';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM tables_to_add_id INTO @ObjectId, @SchemaName, @TableName;
    END;
    CLOSE tables_to_add_id;
    DEALLOCATE tables_to_add_id;

    IF OBJECT_ID(N'dbo.student_profile_change_requests', N'U') IS NOT NULL
       AND COL_LENGTH(N'dbo.student_profile_change_requests', N'proposed_values_json') IS NOT NULL
    BEGIN
        UPDATE requests
        SET proposed_values_json = JSON_MODIFY(
            requests.proposed_values_json,
            N'$.college_id',
            college_ids.new_id
        )
        FROM dbo.student_profile_change_requests AS requests
        CROSS APPLY OPENJSON(
            CASE WHEN ISJSON(requests.proposed_values_json) = 1
                 THEN requests.proposed_values_json ELSE N'{}' END
        )
        WITH (college_id NVARCHAR(36) N'$.college_id') AS proposed
        JOIN #IdMap AS college_ids
            ON college_ids.table_name = N'colleges'
           AND college_ids.old_id = TRY_CONVERT(UNIQUEIDENTIFIER, proposed.college_id);
    END;

    DECLARE foreign_columns CURSOR LOCAL FAST_FORWARD FOR
        SELECT parent_schema, parent_table, parent_column, migration_column
        FROM #ForeignKeys;
    OPEN foreign_columns;
    FETCH NEXT FROM foreign_columns INTO @SchemaName, @TableName, @ColumnName, @MigrationColumn;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' ADD ' + QUOTENAME(@MigrationColumn) + N' INT NULL;';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM foreign_columns INTO @SchemaName, @TableName, @ColumnName, @MigrationColumn;
    END;
    CLOSE foreign_columns;
    DEALLOCATE foreign_columns;

    DECLARE foreign_values CURSOR LOCAL FAST_FORWARD FOR
        SELECT parent_schema, parent_table, parent_column, migration_column,
               referenced_schema, referenced_table, referenced_column, parent_nullable
        FROM #ForeignKeys;
    OPEN foreign_values;
    FETCH NEXT FROM foreign_values
        INTO @SchemaName, @TableName, @ColumnName, @MigrationColumn,
             @ReferencedSchema, @ReferencedTable, @ReferencedColumn, @Nullable;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'UPDATE p SET ' + QUOTENAME(@MigrationColumn) + N' = r.__migrate_int_id'
                 + N' FROM ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName) + N' AS p'
                 + N' JOIN ' + QUOTENAME(@ReferencedSchema) + N'.' + QUOTENAME(@ReferencedTable) + N' AS r'
                 + N' ON p.' + QUOTENAME(@ColumnName) + N' = r.' + QUOTENAME(@ReferencedColumn) + N';'
                 + N' IF EXISTS (SELECT 1 FROM ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' WHERE ' + QUOTENAME(@ColumnName) + N' IS NOT NULL AND '
                 + QUOTENAME(@MigrationColumn) + N' IS NULL)'
                 + N' BEGIN; THROW 51006, ''Could not map an existing foreign key to an integer ID.'', 1; END;';
        EXEC sys.sp_executesql @Sql;
        IF @Nullable = 0
        BEGIN
            SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                     + N' ALTER COLUMN ' + QUOTENAME(@MigrationColumn) + N' INT NOT NULL;';
            EXEC sys.sp_executesql @Sql;
        END;
        FETCH NEXT FROM foreign_values
            INTO @SchemaName, @TableName, @ColumnName, @MigrationColumn,
                 @ReferencedSchema, @ReferencedTable, @ReferencedColumn, @Nullable;
    END;
    CLOSE foreign_values;
    DEALLOCATE foreign_values;

    DECLARE old_columns CURSOR LOCAL FAST_FORWARD FOR
        SELECT object_id, schema_name, table_name FROM #Tables;
    OPEN old_columns;
    FETCH NEXT FROM old_columns INTO @ObjectId, @SchemaName, @TableName;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' DROP COLUMN id;';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM old_columns INTO @ObjectId, @SchemaName, @TableName;
    END;
    CLOSE old_columns;
    DEALLOCATE old_columns;

    DECLARE old_foreign_columns CURSOR LOCAL FAST_FORWARD FOR
        SELECT parent_schema, parent_table, parent_column
        FROM #ForeignKeys;
    OPEN old_foreign_columns;
    FETCH NEXT FROM old_foreign_columns INTO @SchemaName, @TableName, @ColumnName;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' DROP COLUMN ' + QUOTENAME(@ColumnName) + N';';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM old_foreign_columns INTO @SchemaName, @TableName, @ColumnName;
    END;
    CLOSE old_foreign_columns;
    DEALLOCATE old_foreign_columns;

    DECLARE rename_ids CURSOR LOCAL FAST_FORWARD FOR
        SELECT schema_name, table_name FROM #Tables;
    OPEN rename_ids;
    FETCH NEXT FROM rename_ids INTO @SchemaName, @TableName;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @ObjectName = QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                        + N'.' + QUOTENAME(N'__migrate_int_id');
        EXEC sys.sp_rename
            @objname = @ObjectName,
            @newname = N'id',
            @objtype = N'COLUMN';
        FETCH NEXT FROM rename_ids INTO @SchemaName, @TableName;
    END;
    CLOSE rename_ids;
    DEALLOCATE rename_ids;

    DECLARE rename_foreign_columns CURSOR LOCAL FAST_FORWARD FOR
        SELECT parent_schema, parent_table, parent_column, migration_column
        FROM #ForeignKeys;
    OPEN rename_foreign_columns;
    FETCH NEXT FROM rename_foreign_columns INTO @SchemaName, @TableName, @ColumnName, @MigrationColumn;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @ObjectName = QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                        + N'.' + QUOTENAME(@MigrationColumn);
        EXEC sys.sp_rename
            @objname = @ObjectName,
            @newname = @ColumnName,
            @objtype = N'COLUMN';
        FETCH NEXT FROM rename_foreign_columns INTO @SchemaName, @TableName, @ColumnName, @MigrationColumn;
    END;
    CLOSE rename_foreign_columns;
    DEALLOCATE rename_foreign_columns;

    DECLARE restore_keys CURSOR LOCAL FAST_FORWARD FOR
        SELECT t.schema_name, t.table_name, k.constraint_name,
               k.constraint_type, k.index_type_desc, k.key_columns
        FROM #KeyConstraints AS k
        JOIN #Tables AS t ON t.object_id = k.object_id;
    DECLARE @ConstraintType CHAR(2);
    DECLARE @IndexType NVARCHAR(60);
    DECLARE @KeyColumns NVARCHAR(MAX);
    OPEN restore_keys;
    FETCH NEXT FROM restore_keys
        INTO @SchemaName, @TableName, @ConstraintName, @ConstraintType, @IndexType, @KeyColumns;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' ADD CONSTRAINT ' + QUOTENAME(@ConstraintName) + N' '
                 + CASE WHEN @ConstraintType = 'PK' THEN N'PRIMARY KEY ' ELSE N'UNIQUE ' END
                 + @IndexType + N' (' + @KeyColumns + N');';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM restore_keys
            INTO @SchemaName, @TableName, @ConstraintName, @ConstraintType, @IndexType, @KeyColumns;
    END;
    CLOSE restore_keys;
    DEALLOCATE restore_keys;

    DECLARE restore_indexes CURSOR LOCAL FAST_FORWARD FOR
        SELECT t.schema_name, t.table_name, i.index_name, i.is_unique,
               i.type_desc, i.key_columns, i.included_columns, i.filter_definition
        FROM #Indexes AS i
        JOIN #Tables AS t ON t.object_id = i.object_id
        WHERE i.uses_display_serial = 0;
    DECLARE @IsUnique BIT;
    DECLARE @KeyList NVARCHAR(MAX);
    DECLARE @IncludeList NVARCHAR(MAX);
    DECLARE @Filter NVARCHAR(MAX);
    OPEN restore_indexes;
    FETCH NEXT FROM restore_indexes
        INTO @SchemaName, @TableName, @ConstraintName, @IsUnique,
             @IndexType, @KeyList, @IncludeList, @Filter;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'CREATE ' + CASE WHEN @IsUnique = 1 THEN N'UNIQUE ' ELSE N'' END
                 + @IndexType + N' INDEX ' + QUOTENAME(@ConstraintName)
                 + N' ON ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' (' + @KeyList + N')'
                 + CASE WHEN @IncludeList IS NULL THEN N'' ELSE N' INCLUDE (' + @IncludeList + N')' END
                 + CASE WHEN @Filter IS NULL THEN N'' ELSE N' WHERE ' + @Filter END
                 + N';';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM restore_indexes
            INTO @SchemaName, @TableName, @ConstraintName, @IsUnique,
                 @IndexType, @KeyList, @IncludeList, @Filter;
    END;
    CLOSE restore_indexes;
    DEALLOCATE restore_indexes;

    DECLARE restore_foreign_keys CURSOR LOCAL FAST_FORWARD FOR
        SELECT parent_schema, parent_table, parent_column, referenced_schema,
               referenced_table, referenced_column, constraint_name,
               delete_action_desc, update_action_desc
        FROM #ForeignKeys;
    OPEN restore_foreign_keys;
    FETCH NEXT FROM restore_foreign_keys
        INTO @SchemaName, @TableName, @ColumnName, @ReferencedSchema,
             @ReferencedTable, @ReferencedColumn, @ConstraintName,
             @Action, @IndexType;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'ALTER TABLE ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N' WITH CHECK ADD CONSTRAINT ' + QUOTENAME(@ConstraintName)
                 + N' FOREIGN KEY (' + QUOTENAME(@ColumnName) + N') REFERENCES '
                 + QUOTENAME(@ReferencedSchema) + N'.' + QUOTENAME(@ReferencedTable)
                 + N' (' + QUOTENAME(@ReferencedColumn) + N')'
                 + CASE WHEN @Action = N'NO_ACTION' THEN N'' ELSE N' ON DELETE ' + REPLACE(@Action, N'_', N' ') END
                 + CASE WHEN @IndexType = N'NO_ACTION' THEN N'' ELSE N' ON UPDATE ' + REPLACE(@IndexType, N'_', N' ') END
                 + N';';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM restore_foreign_keys
            INTO @SchemaName, @TableName, @ColumnName, @ReferencedSchema,
                 @ReferencedTable, @ReferencedColumn, @ConstraintName,
                 @Action, @IndexType;
    END;
    CLOSE restore_foreign_keys;
    DEALLOCATE restore_foreign_keys;

    DECLARE reseed_empty_tables CURSOR LOCAL FAST_FORWARD FOR
        SELECT schema_name, table_name FROM #Tables;
    OPEN reseed_empty_tables;
    FETCH NEXT FROM reseed_empty_tables INTO @SchemaName, @TableName;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @Sql = N'IF NOT EXISTS (SELECT 1 FROM ' + QUOTENAME(@SchemaName) + N'.' + QUOTENAME(@TableName)
                 + N') DBCC CHECKIDENT (N''' + @SchemaName + N'.' + @TableName + N''', RESEED, 1);';
        EXEC sys.sp_executesql @Sql;
        FETCH NEXT FROM reseed_empty_tables INTO @SchemaName, @TableName;
    END;
    CLOSE reseed_empty_tables;
    DEALLOCATE reseed_empty_tables;

    IF OBJECT_ID(N'dbo.user_sessions', N'U') IS NOT NULL
       AND COL_LENGTH(N'dbo.user_sessions', N'is_active') IS NOT NULL
    BEGIN
        UPDATE dbo.user_sessions
        SET is_active = 0,
            revoked_at = COALESCE(revoked_at, SYSUTCDATETIME())
        WHERE is_active = 1;
    END;

    COMMIT TRANSACTION;
    PRINT N'Application IDs and foreign keys were remapped to INT IDENTITY. Existing sessions were revoked.';
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
