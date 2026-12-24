-- Store metadata for staff-uploaded examination papers.
SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF COL_LENGTH(N'dbo.examinations', N'paper_file_name') IS NULL
    ALTER TABLE dbo.examinations ADD paper_file_name NVARCHAR(255) NULL;

IF COL_LENGTH(N'dbo.examinations', N'paper_file_path') IS NULL
    ALTER TABLE dbo.examinations ADD paper_file_path NVARCHAR(255) NULL;

COMMIT TRANSACTION;
