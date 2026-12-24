-- Add answer keys and candidate answers for uploaded-paper MCQ exams.
SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF OBJECT_ID(N'dbo.exam_paper_answer_keys', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.exam_paper_answer_keys (
        id INT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_exam_paper_answer_keys PRIMARY KEY,
        exam_id INT NOT NULL,
        question_number INT NOT NULL,
        correct_option CHAR(1) NOT NULL,
        marks NUMERIC(8, 2) NOT NULL,
        negative_marks NUMERIC(8, 2) NOT NULL
            CONSTRAINT DF_exam_paper_answer_keys_negative_marks DEFAULT (0),
        created_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_exam_paper_answer_keys_created DEFAULT SYSUTCDATETIME(),
        updated_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_exam_paper_answer_keys_updated DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_exam_paper_answer_keys_exam
            FOREIGN KEY (exam_id) REFERENCES dbo.examinations(id) ON DELETE CASCADE,
        CONSTRAINT UQ_exam_paper_answer_key_question UNIQUE (exam_id, question_number),
        CONSTRAINT CK_exam_paper_answer_keys_option CHECK (correct_option IN ('A', 'B', 'C', 'D')),
        CONSTRAINT CK_exam_paper_answer_keys_marks CHECK (marks > 0 AND negative_marks >= 0),
        CONSTRAINT CK_exam_paper_answer_keys_number CHECK (question_number > 0)
    );
END;

IF OBJECT_ID(N'dbo.student_paper_answers', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.student_paper_answers (
        id INT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_student_paper_answers PRIMARY KEY,
        attempt_id INT NOT NULL,
        question_number INT NOT NULL,
        selected_option CHAR(1) NULL,
        is_marked_for_review BIT NOT NULL
            CONSTRAINT DF_student_paper_answers_review DEFAULT (0),
        answered_at DATETIME2(3) NULL,
        created_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_student_paper_answers_created DEFAULT SYSUTCDATETIME(),
        updated_at DATETIME2(3) NOT NULL
            CONSTRAINT DF_student_paper_answers_updated DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_student_paper_answers_attempt
            FOREIGN KEY (attempt_id) REFERENCES dbo.student_examination_attempts(id) ON DELETE CASCADE,
        CONSTRAINT UQ_student_paper_answer_question UNIQUE (attempt_id, question_number),
        CONSTRAINT CK_student_paper_answers_option CHECK (selected_option IS NULL OR selected_option IN ('A', 'B', 'C', 'D')),
        CONSTRAINT CK_student_paper_answers_number CHECK (question_number > 0)
    );
END;

COMMIT TRANSACTION;
