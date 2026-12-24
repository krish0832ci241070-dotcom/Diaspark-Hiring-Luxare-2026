-- Keep prior examination paper uploads when replacing or removing a paper.
SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF OBJECT_ID(N'dbo.examination_paper_versions', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.examination_paper_versions (
        id INT IDENTITY(1,1) NOT NULL,
        exam_id INT NOT NULL,
        file_name NVARCHAR(255) NOT NULL,
        stored_file_name NVARCHAR(255) NOT NULL,
        is_current BIT NOT NULL
            CONSTRAINT DF_exam_paper_versions_current DEFAULT (1),
        created_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_exam_paper_versions_created DEFAULT SYSUTCDATETIME(),
        updated_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_exam_paper_versions_updated DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_examination_paper_versions PRIMARY KEY CLUSTERED (id),
        CONSTRAINT FK_exam_paper_versions_exam FOREIGN KEY (exam_id)
            REFERENCES dbo.examinations(id) ON DELETE NO ACTION
    );
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_exam_paper_versions_exam'
      AND object_id = OBJECT_ID(N'dbo.examination_paper_versions')
)
    CREATE NONCLUSTERED INDEX IX_exam_paper_versions_exam
        ON dbo.examination_paper_versions(exam_id, is_current);

INSERT INTO dbo.examination_paper_versions
    (exam_id, file_name, stored_file_name, is_current, created_at, updated_at)
SELECT e.id, e.paper_file_name, e.paper_file_path, 1, e.updated_at, e.updated_at
FROM dbo.examinations AS e
WHERE e.paper_file_name IS NOT NULL
  AND e.paper_file_path IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dbo.examination_paper_versions AS v
      WHERE v.exam_id = e.id
        AND v.stored_file_name = e.paper_file_path
  );

COMMIT TRANSACTION;
