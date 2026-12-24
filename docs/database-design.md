# Diaspark Hiring – Database Design Reference (Step 2)

**Database Engine:** Microsoft SQL Server (T-SQL)  
**Base Schema Tables:** 33  
**Documented Core Tables:** 31; additive migrations create additional tables.  
**Schema File:** [schema.sql](../database/schema.sql)  
**Seed Data:** Startup demo seeding is disabled. Use `python -m app.database.bootstrap_admin` to create the first administrator and required RBAC configuration.

---

## Global Design Rules
1. **Identifiers:** Entity tables use `INT IDENTITY(1,1)` primary keys and integer foreign keys. Client-generated proctoring event IDs remain UUIDs because they are not database entity keys.
2. **Audit Timestamps:** Every table includes `created_at` and `updated_at` (`DATETIME2(3)` defaulting to `SYSUTCDATETIME()`).
3. **Referential Integrity:** Foreign keys avoid multiple cascade paths in SQL Server (`ON DELETE NO ACTION` on multi-parent references; `ON DELETE CASCADE` only on strictly owned child tables such as `question_options`, `attempt_questions`, `examination_activity_logs`, `proctoring_events`, and `interview_feedback`).
4. **Confidentiality Guarantees:**
   - Passwords are stored exclusively as Argon2id hashes (`users.password_hash`).
   - Correct answers live in `question_options.is_correct` and are never queried or serialized in student-facing endpoints.
   - Confidential evaluation results and feedback live in `examination_results`, `interview_evaluations`, and `interview_feedback`.

---

## Table-by-Table Documentation

### Section 1: Authentication
| # | Table | Purpose & Key Relationships |
| :-: | :--- | :--- |
| 1 | `roles` | Defines RBAC roles (`SUPER_ADMIN`, `HR_ADMIN`, `INTERVIEWER`, `STUDENT`). Referenced by `users.role_id`. |
| 2 | `users` | Central user credentials and employee metadata. Unique `email`; FK to `roles`. |
| 3 | `user_sessions` | Tracks active JWT refresh tokens (`session_jti`, `refresh_token_hash`) to support logout revocation and single-session exam enforcement. |

### Section 2: College & Recruitment
| # | Table | Purpose & Key Relationships |
| :-: | :--- | :--- |
| 4 | `colleges` | Master list of participating colleges (`code` unique) and TPO contact info. |
| 5 | `students` | Student academic profile (`college_id`, `user_id`, `student_code`, `registration_number`, `branch`, `graduation_year`, `resume_url`). |
| 6 | `campus_drives` | Recruitment drive definitions, date, location, eligible branches/years JSON, registration cap, and rounds config. |
| 7 | `drive_colleges` | Many-to-many join between `campus_drives` and `colleges`. |
| 8 | `student_drive_registrations` | Many-to-many registration linking `students` to `campus_drives` (`REGISTERED`, `SHORTLISTED`, `DISQUALIFIED`, `WITHDRAWN`). |

### Section 3: Examination Management
| # | Table | Purpose & Key Relationships |
| :-: | :--- | :--- |
| 9 | `examinations` | Exam metadata tied to a `campus_drive`, with duration, total questions/marks, passing marks, start/end windows, and publish state. |
| 10 | `exam_examiners` | Assigns examiners to examinations and records the assigning user. |
| 11 | `examination_categories` | The 11 standardized aptitude & technical categories. |
| 12 | `questions` | Question bank items linked to `examination_categories` with difficulty (`EASY`/`MEDIUM`/`HARD`), marks, negative marks, and optional explanation. |
| 13 | `question_options` | Strictly 4 options (`A`–`D`) per question with `is_correct` flag (restricted to HR/Admin/Evaluator logic). |
| 14 | `examination_question_rules` | Configures category and optional difficulty quotas per examination for randomized paper generation. |
| 15 | `student_examination_assignments` | Assigns an examination to a student (`UQ_sea_exam_student` prevents duplicates). |
| 16 | `student_examination_attempts` | Tracks an individual attempt, server `started_at`, `must_submit_at`, `submitted_at`, `violation_count`, and `is_locked`. |
| 17 | `attempt_questions` | Persists the exact randomized question sequence (`question_order`) and shuffled option sequence (`option_order_json`) so browser refreshes return the identical paper. |
| 18 | `student_answers` | Stores the student's selected option and `is_marked_for_review` per `attempt_question_id`. |
| 19 | `examination_results` | Stores backend-computed scores, negative marks, percentage, pass/fail status, proctoring review status, and audited manual override info. |
| 20 | `examination_paper_versions` | Keeps upload metadata and current/archive status for each paper version; file contents remain in persistent backend upload storage. |

### Section 4: Security & Proctoring
| # | Table | Purpose & Key Relationships |
| :-: | :--- | :--- |
| 21 | `examination_security_settings` | 1-to-1 per exam: fullscreen, max tab switches, warning toggle, auto-submit threshold, copy/paste/right-click, webcam/screen flags, mobile permission, SEB requirement, single-session toggle. |
| 22 | `examination_activity_logs` | Timestamped anti-cheating events (`TAB_SWITCH`, `WINDOW_BLUR`, `FULLSCREEN_EXIT`, `COPY_ATTEMPT`, etc.) per attempt. |
| 23 | `proctoring_sessions` | Optional webcam proctoring session linked 1-to-1 to an attempt, tracking consent, verification, baseline photo, and risk score. |
| 24 | `proctoring_events` | Individual proctoring observations (`FACE_MISSING`, `MULTIPLE_FACES`, `PERIODIC_CHECK`) with confidence scores and snapshots. |

### Section 5: Interview Management
| # | Table | Purpose & Key Relationships |
| :-: | :--- | :--- |
| 25 | `interview_rounds` | Ordered interview rounds (`TECHNICAL`, `HR`, `MANAGERIAL`, `FINAL`) within a campus drive. |
| 26 | `interview_schedules` | Schedules a student into a round with time slot, mode, room/link, and `is_published_to_student` visibility flag. |
| 27 | `interviewers` | Links Diaspark employee `users` to interviewer designations and expertise areas. |
| 28 | `interview_evaluations` | Confidential interviewer scorecard (`technical_score`, `communication_score`, `problem_solving_score`, `overall_score`, `decision`, `internal_remarks`). |
| 29 | `interview_feedback` | Granular topic/question-level feedback items under an `interview_evaluation`. |

### Section 6: Reporting & Auditing
| # | Table | Purpose & Key Relationships |
| :-: | :--- | :--- |
| 30 | `audit_logs` | Immutable audit trail of logins, manual mark overrides, security setting edits, and administrative actions. |
| 31 | `report_exports` | Logs every Excel report generation with user, drive/exam scope, filters, filename, and exported row count. |
