# Diaspark Hiring – Installation & Deployment Guide

## Option 1: Docker Compose (Recommended)

1. Copy `.env.example` to `.env`, then replace the SQL Server and JWT placeholders with unique local secrets. Keep the SQL Server password in `MSSQL_SA_PASSWORD` synchronized with the URL-encoded password in `DATABASE_URL`. Keep `AUTO_SEED_ON_STARTUP=false` for normal setup; if demo seeding is deliberately enabled, set a private `DEMO_SEED_PASSWORD`. Never commit `.env`.
2. Start MS SQL Server, FastAPI backend, and React/Nginx frontend:
   ```bash
   docker compose up --build -d
   ```
3. Create the `DiasparkHiring` database (if not created) and run the T-SQL schema:
   ```bash
   docker exec -it diaspark-mssql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "<your SQL Server password>" -C -Q "CREATE DATABASE DiasparkHiring;"
   ```
   Startup demo seeding is disabled by default. For a fresh database, create the schema and apply required migrations before starting the backend; the schema uses integer identity primary keys and integer foreign keys. For an existing UUID-based database, back it up and apply migration 008 before applying the updated additive migrations below.
   Apply [004_exam_paper_attachments.sql](../database/migrations/004_exam_paper_attachments.sql) to the same database before using examination paper uploads:
   ```powershell
   docker cp "database\migrations\004_exam_paper_attachments.sql" diaspark-mssql:/tmp/004_exam_paper_attachments.sql
   docker exec -it diaspark-mssql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "<your SQL Server password>" -C -b -d DiasparkHiring -i /tmp/004_exam_paper_attachments.sql
   ```
   Apply [006_exam_paper_version_archive.sql](../database/migrations/006_exam_paper_version_archive.sql) after migration 004 and before using the updated paper upload flow. It records existing papers and retains uploaded files when they are replaced or removed:
   ```powershell
   docker cp "database\migrations\006_exam_paper_version_archive.sql" diaspark-mssql:/tmp/006_exam_paper_version_archive.sql
   docker exec -it diaspark-mssql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "<your SQL Server password>" -C -b -d DiasparkHiring -i /tmp/006_exam_paper_version_archive.sql
   ```
   Paper files remain in the persistent `backend_uploads` volume; the database stores each version's filename, stored filename, and current/archive status.
   For an existing UUID-based database, stop the backend, verify a database backup, and apply [008_integer_primary_keys.sql](../database/migrations/008_integer_primary_keys.sql). It remaps existing rows and relationships to integer identity IDs, and revokes existing sessions. It must run before applying updated migrations 002 through 006, whose new tables and foreign keys use integers. Do not run this migration against an unbacked-up production database. Fresh databases created from `schema.sql` already use integer IDs, so migration 008 will detect that and skip.
   For an existing Docker deployment, back up any files under `/app/app/uploads/exam-papers` from the current backend container before recreating it; older Compose configurations did not mount that actual upload path.
   Uploaded papers are limited to PDF, DOCX, XLSX, XLS, PNG, JPG, or JPEG files up to 20 MB and are stored in the persistent `backend_uploads` Docker volume. Authorized staff can access them from Exam Management; assigned students can access them only during an active exam attempt.
   To enable uploaded-paper exams with an answer key, apply [005_paper_exam_answers.sql](../database/migrations/005_paper_exam_answers.sql) to the same database before starting the updated backend:
   ```powershell
   docker cp "database\migrations\005_paper_exam_answers.sql" diaspark-mssql:/tmp/005_paper_exam_answers.sql
   docker exec -it diaspark-mssql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "<your SQL Server password>" -C -b -d DiasparkHiring -i /tmp/005_paper_exam_answers.sql
   ```
   Before enabling exam session security, apply [002_exam_security_sessions.sql](../database/migrations/002_exam_security_sessions.sql) to the same database using SSMS or `sqlcmd`. For example, from the repository root with `sqlcmd` installed on Windows:
   ```powershell
   sqlcmd -S localhost,1433 -d DiasparkHiring -U sa -P "<your SQL Server password>" -C -b -i "database\migrations\002_exam_security_sessions.sql"
   ```
   The migration is additive and idempotent; `create_all` does not apply schema changes to existing SQL Server tables. Do not run this against a different database than the one configured for the backend.
   Before enabling student profile update requests, apply [003_student_profile_change_requests.sql](../database/migrations/003_student_profile_change_requests.sql) to that same database:
   ```powershell
   sqlcmd -S localhost,1433 -d DiasparkHiring -U sa -P "<your SQL Server password>" -C -b -i "database\migrations\003_student_profile_change_requests.sql"
   ```
   This additive migration creates only the profile-change request table and indexes; it does not edit existing candidate records.
4. Open the application:
   - **Web App (React White & Green UI):** `http://localhost`
   - **API Swagger Docs:** `http://localhost:8000/docs`

---

## Option 2: Local Development (Without Docker)

### 1. Database (Microsoft SQL Server)
In SSMS, connect to your SQL Server instance and create the database if it does not already exist:

```sql
IF DB_ID(N'DiasparkHiring') IS NULL
    CREATE DATABASE DiasparkHiring;
GO
```

Select `DiasparkHiring` in SSMS, then run [schema.sql](../database/schema.sql). This creates integer identity primary keys and integer foreign keys. Do not run demo seed data; startup seeding is disabled.

Do not drop your existing SQLite database to switch to SQL Server. Point the backend at the SQL Server database using `DATABASE_URL` in `backend/.env`; set the URL for your own server/instance and authentication method. Startup demo seeding is disabled by default.

Before starting the updated backend, select the target database in SSMS and execute [002_exam_security_sessions.sql](../database/migrations/002_exam_security_sessions.sql). Alternatively, from the repository root use Windows integrated authentication:

```powershell
sqlcmd -S ".\SQLEXPRESS" -d DiasparkHiring -E -b -i "database\migrations\002_exam_security_sessions.sql"
```

Replace `.\SQLEXPRESS` with your SQL Server instance. The migration must be applied to an existing application schema and does not create or delete candidate/examination data.

Apply the profile-approval migration to the same database before deploying student profile updates:

```powershell
sqlcmd -S ".\SQLEXPRESS" -d DiasparkHiring -E -b -i "database\migrations\003_student_profile_change_requests.sql"
```

This migration adds a request table; it does not modify existing student data. Student profile edits remain pending until an Admin approves or rejects them.

Apply the examination-paper attachment migration to the same database before using paper uploads:

```powershell
sqlcmd -S ".\SQLEXPRESS" -d DiasparkHiring -E -b -i "database\migrations\004_exam_paper_attachments.sql"
```

Uploaded examination papers are limited to PDF, DOCX, XLSX, XLS, PNG, JPG, or JPEG files up to 20 MB. Staff can download them from Exam Management, and only the assigned student with a valid active examination session can access a paper from the test page.

Apply the paper-version archive migration after migration 004 and before using the updated upload flow:

```powershell
sqlcmd -S ".\SQLEXPRESS" -d DiasparkHiring -E -b -i "database\migrations\006_exam_paper_version_archive.sql"
```

It records existing paper metadata and keeps replaced or removed paper files in the backend uploads directory. In Docker deployments, that directory is backed by the persistent `backend_uploads` volume.

For an existing UUID-based database, stop the backend, verify a database backup, and run the integer-ID migration before applying updated migrations 002 through 006:

```powershell
sqlcmd -S ".\SQLEXPRESS" -d DiasparkHiring -E -b -i "database\migrations\008_integer_primary_keys.sql"
```

The migration remaps existing application rows and foreign keys to integer identity IDs and revokes old sessions. Run any still-required migrations 002 through 006 after it. It is not needed for a fresh database created from the current `schema.sql`; if run there, it detects integer IDs and skips. Never run it without a verified backup.

Uploaded-paper MCQ exams also require [005_paper_exam_answers.sql](../database/migrations/005_paper_exam_answers.sql). Apply it to the same database before starting the updated backend:

```powershell
sqlcmd -S ".\SQLEXPRESS" -d DiasparkHiring -E -b -i "database\migrations\005_paper_exam_answers.sql"
```

Paper-based MCQ exams display the uploaded paper after the student starts and use a separate XLSX/XLS answer key with `question_number`, `correct_option`, and optional `marks` and `negative_marks` columns. The answer key must include one row per exam question, and paper/key files cannot be changed after an attempt starts.

### Fresh setup without demo records

After running `schema.sql` and the required migrations against `DiasparkHiring`, keep `AUTO_SEED_ON_STARTUP` false or unset and `DATABASE_URL` pointed at that same SQL Server database.

From PowerShell, run the one-time bootstrap command from the backend directory:

```powershell
Set-Location "backend"
python -m app.database.bootstrap_admin
```

The command prompts for the first Super Admin name, email, and password. It creates the application roles and permissions plus that single administrator, and refuses to run when any user already exists or when connected to a database other than `DiasparkHiring`. Use the new Super Admin account in the application to create other staff and user accounts. The password is entered interactively and is not stored in plain text.

If the Super Admin password is forgotten, run `python -m app.database.reset_super_admin_password` from the backend directory. It verifies the target database, prompts for the Super Admin email and a new password, and revokes existing sessions; the password is never printed.

### Administrator accounts

The project does not publish shared administrator credentials. Create the first Super Admin with the interactive bootstrap command above; use the Admin Management page to create additional staff accounts. Passwords are stored as one-way hashes and must never be added to source control or documentation.

### Examination proctoring limitations
Proctoring is optional and must be enabled per examination. When enabled, a detected tab switch or loss of window focus immediately ends the attempt and signs the candidate out; the default outcome is administrator review, and an administrator can restore eligibility after review. Browser focus, tab, and shortcut monitoring are best-effort signals, not operating-system security controls; a regular website cannot reliably identify every external AI app or website, prevent all screenshots, or detect photographs from another device. Optional camera checks process sampled frames transiently for face presence and multiple faces; images are not stored, and gaze detection is not implemented. Camera anomalies should be reviewed by an administrator. The default violation action for other recorded violations is administrator review; automatic disqualification is configurable. Use a managed lockdown browser if stronger controls are required.

### Firebase authentication
Email/password sign-in is verified against the SQL Server user's password hash. The optional Google button signs in through Firebase, then sends the Firebase ID token to FastAPI. FastAPI verifies the token for `FIREBASE_PROJECT_ID` and maps its verified email to a user in SQL Server; SQL Server remains the source of application roles and profile data.

1. In Firebase Console, enable **Authentication → Sign-in method → Google**. Add `localhost` under **Authentication → Settings → Authorized domains** if it is not already listed.
2. Admin/staff Google sign-in must match an active `dbo.users` email. A new Google account using **Continue with Google** on Student Login is routed to the candidate registration form. Its account remains pending until an Admin approves it and assigns an examination. Candidate details must be submitted at least 24 hours before the examination window opens.
3. Configure the Firebase web app values in `frontend/.env.local` and set `FIREBASE_PROJECT_ID` in `backend/.env`. Local env files are ignored by Git.

Students are routed only to **My Examinations** and the examination runner. Pending candidates cannot sign in until approved; approved candidates still need an exam assignment. Admin routes remain role-protected; Super Admin can access all admin pages.

### 2. Backend (Python FastAPI)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend (React + Tailwind CSS)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Horizontal Scaling for Concurrent Exams

The regular Docker Compose stack is intended for development. A separate scale-oriented stack runs the API behind Nginx, shares monitoring events through Redis, and connects to the SQL Server configured in `backend/.env`. Before starting it:

1. Prepare a production SQL Server sized and monitored for the expected write load. Apply the schema and all required migrations once, and provision candidate/exam data. This stack disables automatic seeding on every API replica.
2. Set production secrets and the SQL Server `DATABASE_URL` in `backend/.env`. Ensure the Docker host can reach that SQL Server.
3. If the root `.env` does not exist, create it from the example, then tune the worker and pool settings there:
   ```powershell
   if (!(Test-Path .env)) { Copy-Item .env.example .env }
   ```
   The maximum SQL connection budget is approximately:
   `backend replicas × WEB_CONCURRENCY × (DB_POOL_SIZE + DB_MAX_OVERFLOW)`.
   Keep this within the database's connection capacity; more workers or replicas are not automatically faster.
4. Start with a small replica count, then increase after monitoring the database and application:
   ```powershell
   docker compose --env-file .env -f docker-compose.scale.yml up --build -d --scale backend=4
   ```
   The site is served at `http://localhost` and API docs at `http://localhost/docs`. Scale the API with `--scale backend=N`.

The scale stack is a single-host deployment pattern, not a capacity guarantee or a substitute for high availability. Ten thousand simultaneous students require a realistic staging load test against production-equivalent SQL Server hardware. Include exam-start surges, answer saves, 20-second heartbeats, and webcam checks if enabled. Measure request latency/error rates, SQL CPU/IO, connection-pool waits, and dropped/duplicated answers. Webcam checks alone can generate roughly 667 requests/second at 10,000 active exams with the current 15-second interval. For multi-host deployment, use shared/object storage instead of the local Docker upload volume and provide managed Redis and SQL Server.

---

## Running Security & Exam Flow Tests
```bash
cd backend
pytest -v
```
