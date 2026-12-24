# Diaspark Hiring – REST API & WebSocket Documentation

Swagger / OpenAPI interactive documentation is automatically served by FastAPI at:
- `http://localhost:8000/docs`
- `http://localhost:8000/redoc`

Postman collection: [postman_collection.json](postman_collection.json). Set its `adminEmail` and `adminPassword` variables to credentials for an administrator you created locally; no shared login is included.

---

## Endpoint Summary

### Authentication (`/api/auth`)
- `POST /api/auth/login` — Authenticate with email + Argon2 password; returns access & refresh JWTs and revokes prior student sessions.
- `POST /api/auth/refresh` — Rotate access/refresh tokens.
- `POST /api/auth/logout` — Revoke active session in `user_sessions`.
- `GET /api/auth/me` — Return current user profile and role.

### Colleges (`/api/colleges`) — `SUPER_ADMIN`, `HR_ADMIN`
- `GET /api/colleges`, `POST /api/colleges`, `PUT /api/colleges/{id}`, `DELETE /api/colleges/{id}`

### Students (`/api/students`) — `SUPER_ADMIN`, `HR_ADMIN`
- `GET /api/students`, `POST /api/students`, `GET /api/students/{id}`, `PUT /api/students/{id}`
- `POST /api/students/import-excel` — Bulk import `.xlsx` (`full_name`, `email`, `mobile_number`, `college_code`, `registration_number`, `branch`, `academic_year`, `graduation_year`, `password`).

### Campus Drives (`/api/drives`) — `SUPER_ADMIN`, `HR_ADMIN`
- `GET /api/drives`, `POST /api/drives`, `PUT /api/drives/{id}`, `POST /api/drives/{id}/assign-students`

### Question Bank (`/api/questions`) — `SUPER_ADMIN`, `HR_ADMIN`
- `GET /api/questions/categories` — Lists all 11 standardized categories.
- `GET /api/questions`, `POST /api/questions`, `PUT /api/questions/{id}`, `DELETE /api/questions/{id}`
- `POST /api/questions/import-excel` — Bulk import `.xlsx` (`category`, `question_text`, `option_a`, `option_b`, `option_c`, `option_d`, `correct_option`, `difficulty`, `marks`, `negative_marks`, `explanation`).

### Examinations (`/api/exams`) — `SUPER_ADMIN`, `HR_ADMIN`
- `GET /api/exams`, `POST /api/exams`, `PUT /api/exams/{id}`, `POST /api/exams/{id}/publish`, `POST /api/exams/{id}/assign-students`

### Student Portal & Examination (`/api/student`) — `STUDENT` Only
- `GET /api/student/profile`, `GET /api/student/drive`, `GET /api/student/exams`, `GET /api/student/interviews`
- `POST /api/student/exams/{id}/start` — Starts or resumes attempt; persists CSPRNG randomized paper.
- `GET /api/student/attempts/{id}/questions` — Returns randomized questions/options **without `is_correct`**.
- `POST /api/student/attempts/{id}/answers` — Auto-saves selected option or review flag.
- `POST /api/student/attempts/{id}/submit` — Evaluates on backend and returns only the confirmation message.
- `POST /api/student/attempts/{id}/activity` — Records tab switch, blur, fullscreen exit, copy/paste attempt; broadcasts WS event and triggers auto-submit if threshold reached.

### HR Evaluation & Excel Export (`/api/admin/results`) — `SUPER_ADMIN`, `HR_ADMIN`
- `GET /api/admin/results`, `GET /api/admin/results/{attempt_id}`, `GET /api/admin/results/{attempt_id}/answers`
- `PUT /api/admin/results/{attempt_id}/manual-review` — Audited manual mark override.
- `GET /api/admin/results/export-excel` — Streams 6-sheet `.xlsx` report.

### Interviews (`/api/interviews`, `/api/admin/interviews`)
- `GET /api/interviews`, `POST /api/interviews`, `POST /api/interviews/{round_id}/assign-students`, `POST /api/interviews/{schedule_id}/assign-interviewer`
- `GET /api/interviews/assigned/me`, `GET /api/interviews/submitted/me`, `POST /api/interviews/{schedule_id}/evaluation`
- `GET /api/admin/interviews/results`

### Security, Analytics, Employees & Audit (`/api/admin/...`, `/ws/monitoring`)
- `GET /api/admin/security/events`, `GET /api/admin/security/live-attempts`, `GET /api/admin/security/attempts/{attempt_id}`, `POST /api/admin/security/attempts/{attempt_id}/force-submit`
- `GET /api/admin/security/settings/{exam_id}`, `PUT /api/admin/security/settings/{exam_id}`
- `GET /api/admin/analytics/dashboard`, `GET /api/admin/employees`, `POST /api/admin/employees`, `PUT /api/admin/employees/{id}`, `GET /api/admin/audit-logs`
- `WS /ws/monitoring?token=<JWT>` — Live proctoring event stream for HR & Super Admin.
