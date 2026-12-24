# Diaspark Hiring – System Architecture (Step 1)

**Company:** Diaspark Pvt. Ltd.  
**Product:** Diaspark Hiring – Online Recruitment, Aptitude & Interview Management System  
**Frontend Theme:** React Web Application — **Green & White** Corporate Palette  

---

## 1. System Architecture

Diaspark Hiring follows a **layered client–server architecture** with strict server-side enforcement of examination state, timing, randomization, evaluation, and role-based data visibility.

```mermaid
flowchart TB
    subgraph Clients["Client Layer (React Web App - Green & White UI)"]
        S["Student Portal<br/>(Exam Taker + Proctoring Client)"]
        I["Interviewer Portal<br/>(Assigned Schedules & Evaluation)"]
        A["HR / Super Admin Portal<br/>(Drives, Question Bank, Live Monitor, Reports)"]
    end

    subgraph Gateway["Reverse Proxy / HTTPS Termination (Nginx / Docker)"]
        NG["Nginx Static + API/WS Proxy"]
    end

    subgraph Backend["Application Layer (Python FastAPI)"]
        AUTH["Auth & RBAC Middleware<br/>(JWT + Argon2 + Single-Session Check)"]
        API["REST API Routers<br/>(/auth, /colleges, /students, /drives, /questions, /exams, /student, /admin, /interviews)"]
        WS["WebSocket Hub<br/>(Live Proctoring & Exam Heartbeat)"]
        SVC["Domain Services<br/>(Random Paper Engine, Auto-Evaluator, Audit Logger)"]
        BG["Background Tasks & Workers<br/>(OpenPyXL Multi-Sheet Excel Export, OpenCV Frame Check)"]
    end

    subgraph Data["Data Layer (Microsoft SQL Server)"]
        DB[("MS SQL Server<br/>29 Relational Tables + Transactions")]
        FS["File Storage<br/>(Resumes, Proctoring Snapshots, Generated .xlsx)"]
    end

    S & I & A -->|"HTTPS REST + WSS"| NG
    NG --> AUTH
    AUTH --> API
    AUTH --> WS
    API --> SVC
    WS --> SVC
    SVC --> BG
    SVC -->|"SQLAlchemy + pyodbc"| DB
    BG --> DB
    BG --> FS
```

### Key Architectural Principles
1. **Zero Confidential Leakage:** Student-facing endpoints return only question text and shuffled option labels/IDs. Correct answers (`is_correct`), marks, rankings, pass/fail status, and interviewer feedback are never serialized into student schemas or payloads.
2. **Backend-Authoritative Exam Clock & Paper:** Exam start time, deadline (`expires_at`), remaining seconds, and the exact randomized question/option set are persisted in SQL Server when the student starts the attempt. Browser reloads recover the exact same paper and remaining server time.
3. **Immutable Submissions & Audited Overrides:** Once submitted (manually, by timer expiry, or by violation auto-submit), student answers are locked. Any HR mark override writes to `examination_results` and appends an immutable entry in `audit_logs`.

---

## 2. Technology Architecture

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React.js (Web), Tailwind CSS, React Router, Axios, React Hook Form, Recharts | Responsive SPA with Green & White theme, role-based layouts, analytics charts, exam interface |
| **Backend** | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy ORM, Uvicorn | High-performance async REST APIs, OpenAPI/Swagger docs, request validation, WebSockets |
| **Database** | Microsoft SQL Server (2022+) via `pyodbc` / ODBC Driver 18 | ACID transactions, strict FK constraints, indexed relational schema across 33 base-schema tables |
| **Authentication & Security** | JWT (`PyJWT` / `python-jose`), Argon2 (`argon2-cffi`), Single-session tracking | Access + refresh tokens, salted Argon2 password hashing, active session token validation |
| **Reporting & Bulk Import** | OpenPyXL, Pandas | Multi-sheet formatted `.xlsx` recruitment reports; bulk student & question Excel ingestion |
| **Proctoring & Monitoring** | Browser Visibility/Focus/Fullscreen APIs, WebSockets, OpenCV (`opencv-python-headless`) | Tab-switch/focus tracking, live invigilation stream, optional face/multi-face detection |
| **DevOps & Testing** | Docker, Docker Compose, Postman, Swagger/OpenAPI, Pytest | Reproducible containerized stack, API test suite |

### Frontend Visual Theme (React — Green & White)
- **Primary Brand Green:** `#15803D` (Green 700) / `#16A34A` (Green 600) for primary CTAs, active nav states, progress bars, and headers.
- **Deep Forest Accent:** `#064E3B` (Emerald 900) for high-contrast admin sidebar accents and key typography.
- **Soft Mint Tint:** `#F0FDF4` (Green 50) & `#DCFCE7` (Green 100) for subtle badges, hover states, and instruction callouts.
- **Surfaces & Backgrounds:** `#FFFFFF` (Pure White) cards/panels on `#F8FAFC` / `#F9FAFB` light canvas with `#E2E8F0` crisp borders.
- **Semantic Status Colors:** Emerald Green (Passed/Active/Selected), Amber `#D97706` (Warning/On Hold/Marked for Review), Red `#DC2626` (Violation Alert/Failed/Rejected).

---

## 3. Component Architecture

### 3.1 React Frontend Components
- **Routing & Guards:** `ProtectedRoute` checking JWT auth state and `role` (`SUPER_ADMIN`, `HR_ADMIN`, `INTERVIEWER`, `STUDENT`).
- **Role Layouts:**
  - `AdminLayout`: Green-accented white sidebar (Dashboard, Colleges, Students, Campus Drives, Question Bank, Examinations, Live Monitoring, Results, Excel Reports, Interview Management, Security Settings, Employee Management, Audit Logs).
  - `StudentLayout`: Clean top-bar portal (Dashboard, My Recruitment Drive, My Examinations, Interview Schedule, Profile).
  - `ExamFocusLayout`: Distraction-free full-screen exam runner (hides navigation, displays countdown timer, question palette, security warning banner).
  - `InterviewerLayout`: Focused workspace (Dashboard, Assigned Interviews, Candidate Profiles, Evaluation Forms, Submitted Feedback).
- **Service Layer:** Axios instance with request interceptor (attaches Bearer access token) and response interceptor (silent `/api/auth/refresh` on `401`, forced logout on session revocation).

### 3.2 FastAPI Backend Modules
- **Routers (`app/routers/`):** Thin HTTP controllers for Auth, Colleges, Students, Drives, Questions, Exams, Student Exams, HR Results, Interviews, Security, Analytics, Audit.
- **Services (`app/services/`):**
  - `PaperGeneratorService`: Samples active questions per `examination_question_rules` (category + difficulty quotas), shuffles question & option order with `secrets` CSPRNG, persists `attempt_questions`.
  - `EvaluationService`: Scores `student_answers` against `question_options.is_correct` inside a DB transaction, computes negative marks, percentage, pass/fail, and stores `examination_results`.
  - `ProctoringService`: Logs browser/webcam events, increments violation counters, triggers auto-submit when `violation_count >= max_violations`, broadcasts updates over WebSocket to HR Live Monitoring.
  - `ExcelService`: Parses student/question `.xlsx` uploads via Pandas/OpenPyXL with row-level validation; generates the 6-sheet styled `.xlsx` report workbook.
- **Security & Dependencies (`app/security/`):** `get_current_user`, `require_roles(...)`, single-session validation against `user_sessions`.

---

## 4. User-Role Architecture & RBAC Matrix

| Capability | Super Admin | HR / Recruitment Admin | Interviewer / Evaluator | Student |
| :--- | :---: | :---: | :---: | :---: |
| Manage HR & Interviewer accounts / permissions | Yes | No | No | No |
| View application-wide Audit Logs | Yes | Read (scoped) | No | No |
| Manage Colleges, Students & Excel Bulk Import | Yes | Yes | No | No |
| Create/Manage Campus Drives & Rounds | Yes | Yes | No | Assigned drive info only |
| Manage Question Bank & Answer Keys | Yes | Yes | No | No |
| Configure Exam & Security Settings | Yes | Yes | No | No |
| Live Examination Monitoring & Violation Logs | Yes | Yes | No | No |
| Take Assigned Exam & Save Answers | No | No | No | Yes |
| View Results, Answer Keys & Manual Overrides | Yes | Yes | No | **Never** |
| Export 6-Sheet Excel Reports | Yes | Yes | No | **Never** |
| Schedule Interviews & Assign Interviewers | Yes | Yes | No | View own published schedule |
| Submit Interview Scores & Feedback | Yes | Yes | Assigned candidates only | **Never** |

---

## 5. Examination Workflow

```mermaid
sequenceDiagram
    actor HR as HR / Admin
    participant API as FastAPI Backend
    participant DB as MS SQL Server
    actor ST as Student Browser

    HR->>API: 1. Create Drive, Colleges, Import Students & Questions
    HR->>API: 2. Create Exam + Question Rules + Security Settings -> Publish
    HR->>API: 3. Assign Exam to Students
    ST->>API: 4. POST /api/student/exams/{id}/start
    API->>DB: Verify assignment, single-session, exam window
    API->>DB: Generate unique random questions & shuffled options -> save attempt_questions
    API-->>ST: Return attempt metadata, server expires_at, questions (NO is_correct)
    loop Every answer / heartbeat / security event
        ST->>API: POST /answers (auto-save) & /activity (tab/blur/fullscreen)
        API->>DB: Persist answer or violation event; push WS alert to HR
        opt Violation threshold exceeded & auto_submit enabled
            API->>DB: Lock attempt & trigger Auto-Evaluation
            API-->>ST: 409 / Auto-submitted notification
        end
    end
    ST->>API: 5. POST /api/student/attempts/{id}/submit (or server timer expires)
    API->>DB: Lock attempt -> Evaluate answers -> Insert examination_results
    API-->>ST: Return generic submission confirmation message ONLY
    HR->>API: 6. Review answers, optional manual override (audited), export 6-sheet Excel
```

---

## 6. Interview Workflow

```mermaid
flowchart LR
    A["Aptitude Results<br/>(HR Shortlists Passed Candidates)"] --> B["Create Interview Round<br/>(Technical / HR / Managerial / Final)"]
    B --> C["Schedule Interview<br/>(Date, Time, Mode/Location, Instructions)"]
    C --> D["Assign Student & Interviewer(s)"]
    D --> E["Student Portal<br/>(Sees Schedule & Instructions Only)"]
    D --> F["Interviewer Portal<br/>(Sees Assigned Profile & Eval Form)"]
    F --> G["Submit Scores & Feedback<br/>(Technical, Comm, Problem-Solving, Remarks)"]
    G --> H["Decision Recorded<br/>(Selected / Rejected / On Hold / Next Round)"]
    H --> I["Included in HR Dashboard &<br/>Excel Sheet 6 (Interview Evaluation)"]
```

---

## 7. Security Architecture

1. **Password & Token Security:**
   - Passwords hashed exclusively with **Argon2** (`argon2id`). Plain-text passwords are never stored or logged.
   - Short-lived **JWT Access Tokens** (e.g., 15–30 min) + **Refresh Tokens** stored hashed in `user_sessions`.
   - **Single Active Session Enforcement:** When enabled on an exam, logging in from a new device invalidates prior `user_sessions` rows for that student, preventing concurrent logins during tests.
2. **Backend-Controlled Exam Integrity:**
   - Server records `started_at` and `must_submit_at = min(started_at + duration, exam.end_time)`.
   - Answer submissions after `must_submit_at` (+ small network grace window, e.g., 5s) are rejected or auto-finalized from already-saved `student_answers`.
   - Duplicate attempts are prevented via unique constraints on active `student_examination_assignments` / `student_examination_attempts`.
3. **Layered Anti-Cheating & Honest Technical Boundaries:**
   - **Browser Layer:** `visibilitychange`, `window.blur`, `fullscreenchange`, `contextmenu` disable, `copy`/`cut`/`paste` interception, external link suppression. All events post immediately to `/activity` with server timestamps.
   - **Proctoring Layer (Optional per Exam):** Webcam identity capture & periodic frames analyzed via OpenCV (face presence / multiple faces); proctoring alerts streamed to HR via WebSocket.
   - **Realistic Enforcement:** Tab switches, focus loss, and copy/paste attempts are treated as **risk signals and logged violations** (with configurable warning & auto-submit thresholds). For locked-down OS-level blocking (external apps, OS screenshots, secondary AI tools), exams can require **Safe Exam Browser (SEB)** or managed Android/iOS kiosk environments via `examination_security_settings`.
4. **Confidentiality & Auditability:**
   - Strict Pydantic response schemas guarantee student endpoints never contain `is_correct`, `marks_obtained`, `percentage`, `rank`, `pass_fail_status`, or `interview_feedback`.
   - Every manual mark override, security setting update, and Excel export records `actor_user_id`, timestamp, IP address, and before/after values in `audit_logs` / `report_exports`.

---

## 8. Entity Relationship Diagram (30 Core Tables)

```mermaid
erDiagram
    %% 1. Authentication
    roles ||--o{ users : "assigned to"
    users ||--o{ user_sessions : "owns"
    users ||--o| students : "student profile"
    users ||--o| interviewers : "interviewer profile"

    %% 2. College and Recruitment
    colleges ||--o{ students : "enrolled in"
    campus_drives ||--o{ drive_colleges : "includes"
    colleges ||--o{ drive_colleges : "participates in"
    campus_drives ||--o{ student_drive_registrations : "registers"
    students ||--o{ student_drive_registrations : "applies to"

    %% 3. Examination Management
    campus_drives ||--o{ examinations : "hosts"
    examinations ||--o{ exam_examiners : "assigned to"
    users ||--o{ exam_examiners : "examiner"
    examinations ||--|| examination_security_settings : "configured with"
    examination_categories ||--o{ questions : "categorizes"
    questions ||--o{ question_options : "has 4 options"
    examinations ||--o{ examination_question_rules : "defines quotas"
    examination_categories ||--o{ examination_question_rules : "rule category"
    examinations ||--o{ student_examination_assignments : "assigned to"
    students ||--o{ student_examination_assignments : "receives"
    student_examination_assignments ||--o{ student_examination_attempts : "generates"
    student_examination_attempts ||--o{ attempt_questions : "locks random paper"
    questions ||--o{ attempt_questions : "selected in"
    attempt_questions ||--o| student_answers : "answered by"
    student_examination_attempts ||--o{ student_answers : "contains"
    student_examination_attempts ||--o| examination_results : "evaluated into"

    %% 4. Security and Proctoring
    student_examination_attempts ||--o{ examination_activity_logs : "records violations"
    student_examination_attempts ||--o| proctoring_sessions : "monitored by"
    proctoring_sessions ||--o{ proctoring_events : "emits"

    %% 5. Interview Management
    campus_drives ||--o{ interview_rounds : "conducts"
    interview_rounds ||--o{ interview_schedules : "schedules"
    students ||--o{ interview_schedules : "attends"
    interview_schedules ||--o{ interview_evaluations : "evaluated in"
    interviewers ||--o{ interview_evaluations : "conducts"
    interview_evaluations ||--o{ interview_feedback : "details"

    %% 6. Reporting and Auditing
    users ||--o{ audit_logs : "triggers"
    users ||--o{ report_exports : "exports"
```

### Core 30-Table Inventory by Domain
1. **Authentication (3):** `roles`, `users`, `user_sessions`
2. **College & Recruitment (5):** `colleges`, `students`, `campus_drives`, `drive_colleges`, `student_drive_registrations`
3. **Examination Management (11):** `examinations`, `exam_examiners`, `examination_categories`, `questions`, `question_options`, `examination_question_rules`, `student_examination_assignments`, `student_examination_attempts`, `attempt_questions`, `student_answers`, `examination_results`
4. **Security & Proctoring (4):** `examination_security_settings`, `examination_activity_logs`, `proctoring_sessions`, `proctoring_events`
5. **Interview Management (5):** `interview_rounds`, `interview_schedules`, `interviewers`, `interview_evaluations`, `interview_feedback`
6. **Reporting & Auditing (2):** `audit_logs`, `report_exports`

---

## 9. Project Folder Structure

```text
diaspark-hiring/
├── frontend/                     # React + Tailwind CSS (Green & White Theme)
│   ├── public/
│   ├── src/
│   │   ├── assets/               # Diaspark logo, theme tokens, illustrations
│   │   ├── components/           # Shared UI (Green/White buttons, tables, modals, badges)
│   │   ├── context/              # AuthContext, ExamSecurityContext
│   │   ├── hooks/                # useExamTimer, useTabProctoring, useWebSocket
│   │   ├── layouts/              # AdminLayout, StudentLayout, InterviewerLayout, ExamFocusLayout
│   │   ├── pages/                # Login, Unauthorized, NotFound
│   │   ├── admin/                # Dashboard, Colleges, Students, Drives, Questions, Exams, LiveMonitor, Results, Reports, Interviews, Security, Employees, AuditLogs
│   │   ├── student/              # StudentDashboard, MyDrive, MyExams, ExamInstructions, ExamRunner, ExamSubmitted, InterviewSchedule, Profile
│   │   ├── interviewer/          # InterviewerDashboard, AssignedInterviews, CandidateProfile, EvaluationForm, SubmittedFeedback
│   │   ├── routes/               # AppRouter & Role-based ProtectedRoutes
│   │   ├── services/             # Axios client & modular API clients
│   │   └── utils/                # Formatters, role helpers, validation schemas
│   ├── package.json
│   └── tailwind.config.js
│
├── backend/                      # Python FastAPI
│   ├── app/
│   │   ├── main.py               # FastAPI app, CORS, lifespan, router registration
│   │   ├── core/                 # Config (env), logging, constants
│   │   ├── database/             # SQLAlchemy engine, SessionLocal, base
│   │   ├── models/               # SQLAlchemy ORM models for application tables
│   │   ├── schemas/              # Pydantic request/response schemas (strict student isolation)
│   │   ├── routers/              # auth, colleges, students, drives, questions, exams, student_exams, results, interviews, security, analytics, audit
│   │   ├── services/             # paper_generator, evaluator, excel_service, proctoring_service, analytics_service
│   │   ├── middleware/           # Request audit / exception handlers
│   │   ├── security/             # Argon2 hashing, JWT create/verify, RBAC dependencies, session guard
│   │   ├── reports/              # OpenPyXL 6-sheet workbook builder
│   │   ├── utils/                # CSPRNG helpers, file validation, pagination
│   │   └── tests/                # Pytest API, security & isolation tests
│   ├── requirements.txt
│   └── Dockerfile
│
├── database/
│   ├── schema.sql                # Complete MS SQL Server DDL (33 base-schema tables, constraints, indexes)
│   ├── bootstrap_admin.py        # Creates RBAC configuration and the initial Super Admin; no demo records
│   └── migrations/               # Incremental SQL / Alembic migrations
│
├── docs/
│   ├── architecture.md           # Step 1 system architecture & ERD (this document)
│   ├── database-design.md        # Step 2 detailed table-by-table reference
│   ├── api-documentation.md      # Endpoint contracts & Postman collection guide
│   └── installation.md           # Local & Docker setup guide
│
├── .env.example
├── docker-compose.yml
└── README.md
```
