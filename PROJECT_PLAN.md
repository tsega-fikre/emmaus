# Project Plan — Telegram Human Expert Question Management Platform

## 1. Project Overview
A production-oriented, Telegram-based Human Expert Question Management Platform connecting question senders with qualified human experts across five specialized departments with strict Amharic-only user-facing interfaces, human administrative triage, controlled expert routing, selective answer review workflows, and comprehensive auditability.

## 2. Core Constraints & Guarantees
1. **Human Authority**: All question classification, routing, and answering are performed by verified human administrators and experts.
2. **Strict Amharic Interface**: All user-facing screens, buttons, messages, notifications, error codes, and bot menus are in Amharic (Ethiopic script).
3. **Department Data Isolation & Strict RBAC**: Super Admin, Sub Admin, Department Head, Deputy Head, Expert, Question Sender.
4. **Single-Agent Sequential Execution**: Strict phase-by-phase delivery with regression testing.

## 3. Phased Implementation Roadmap

### Phase 0: Inspection & Foundation [COMPLETED]
- Workspace inspection and environment verification (Ubuntu WSL 2, Python 3.14, Node 22, Docker).
- Git repository initialization and `.gitignore`.
- Architecture and technical specifications (`ARCHITECTURE.md`, `DECISIONS.md`, `PROJECT_PLAN.md`).
- Environment variable specifications (`.env.example`).
- Docker Compose infrastructure definition (PostgreSQL, Redis, Backend, Bot, Frontend, Worker).
- Initial commit & status baseline (`IMPLEMENTATION_STATUS.md`).

### Phase 1: Backend Foundation [COMPLETED]
- FastAPI modular application structure with Pydantic v2 settings.
- PostgreSQL database engine and session factory with SQLAlchemy 2.0 (UUID primary keys, UTC timestamps).
- Alembic database migration environment.
- Complete domain models (22 tables): users, roles, user_roles, departments, specializations, department_members, expert_profiles, expert_specializations, questions, question_messages, attachments, ai_classifications, assignments, answers, answer_reviews, publication_records, notifications, consent_records, expert_availability, escalation_events, system_settings, audit_logs.
- Initial seed data: Roles, 5 initial departments with exact Amharic names, default specializations, system settings.
- Security module: Argon2/bcrypt password hashing, JWT token generation/verification, RBAC dependency injectors with department-level scope.
- Automated API test suite for auth, RBAC, and department seeding with pytest (11/11 passing).

### Phase 2: Telegram Bot Integration [COMPLETED]
- aiogram 3.x bot setup with clean modular routers and webhook/polling flexibility.
- Full Amharic translation string catalogs (`bot/app/locales/am.py`) and trilingual catalogs (`en.py`, `om.py`).
- Sender workflow:
  - Welcome greeting & persistent keyboard menu (ጥያቄ መላክ, የጥያቄዬን ሁኔታ ማየት, የተሰጠኝን መልስ ማየት, የቀድሞ ጥያቄዎቼ, እገዛ).
  - Question ticket creation with unique tracking code (`TKT-YYYY-XXXXX`).
  - Text, voice notes, and document attachment intake.
  - Real-time status lookup and answer retrieval.
- Role-specific bot interfaces for Experts and Department Heads.
- Bot integration tests with mocked Telegram API client (5/5 passing).

### Phase 3: Web Administration Dashboard [COMPLETED]
- React 18 + TypeScript + Vite + Tailwind CSS dashboard matching reference image (`Amharic Church Q&A Dashboard.png`).
- Official church aesthetic:
  - Primary navy: `#183B68`
  - Golden yellow: `#F3E900`
  - Secondary blue: `#315F98`
  - Light background: `#F3F6FB`
  - Main text: `#172B4D`
  - Noto Sans Ethiopic typography
- Role-based views:
  - Super Admin (overview metrics, user management, departments, system settings, audit logs).
  - Sub Admin (incoming question triage, classification queue, sensitivity flagging).
  - Department Head (department backlog, expert workload, manual assignment approval, answer review).
  - Expert (assigned questions, draft editor, review submission, availability toggle).
- Complete 3-language UI resource localization (Amharic, English, Afaan Oromo).
- Frontend tests with Vitest (9/9 passing) and production build verification (0 errors).

### Phase 4: Expert Management [COMPLETED]
- Expert profiles, credentials, and verification workflow (`VERIFIED`, `REJECTED`, `SUSPENDED`).
- Specialization assignment and verification by department heads.
- Dynamic workload tracking (pending question limits, capacity thresholds, utilization rates).
- Availability status scheduling and toggle endpoints (`AVAILABLE`, `BUSY`, `AWAY`, `ON_LEAVE`, `UNAVAILABLE`).
- Workload balancing and capacity metrics.
- Automated tests in `backend/tests/test_experts.py` (2/2 passing).

### Phase 5: Administrative Classification & Triage [COMPLETED]
- Sub Admin and Super Admin manual classification interface (`POST /questions/{id}/reclassify`).
- Department, specialization, urgency, and confidentiality assignment.
- Administrative reporting on triage status (`GET /analytics/triage`).

### Phase 6: Assignment & Answer Workflow [COMPLETED]
- Human-controlled assignment workflow:
  - Database filtering and sorting of eligible experts by department, specialization, workload, and availability.
  - Manual assignment by Department Heads.
- Strict 6-point eligibility verification (active, verified, department match, specialization match, available, below capacity).
- Assignment state machine: Assigned -> Accepted / Declined -> In Progress -> Draft.
- Selective answer review policy engine:
  - Routine questions: direct authorized dispatch.
  - Sensitive questions: mandatory Department Head review and sign-off.
- Private Telegram delivery mechanism with notification queue.
- Public channel publishing module: 4-gate verification (consent, approval, anonymization, super admin sign-off).
- Telegram bot expert handler (`bot/app/handlers/expert.py`).
- Automated tests in `backend/tests/test_workflow.py` (4/4 passing).

### Phase 7: Security, Isolation & Quality Assurance [COMPLETED]
- Super Admin vs Sub Admin hierarchy enforcement:
  - Sub Admin cannot create Super Admin or Sub Admin accounts (403 Forbidden).
  - Sub Admin cannot modify, deactivate, or delete Super Admin accounts (403 Forbidden).
  - Deactivation guard protects last active Super Admin.
- Department isolation:
  - Department Heads and Experts strictly restricted to their own department's data.
- State machine tampering prevention:
  - Status transitions strictly controlled by workflow rules.
- Trilingual localization across frontend and bot (Amharic, English, Afaan Oromo).
- Automated tests in `backend/tests/test_security_and_isolation.py` (6/6 passing).

### Phase 8: Release Preparation & Packaging [COMPLETED]
- Production Docker Compose configuration with multi-stage builds and Nginx reverse proxy.
- All Docker container images built and verified (`docker compose build` 100% successful).
- Database backup and restoration runbooks (`BACKUP_AND_RESTORE.md`) and automated backup script (`scripts/backup_db.sh`).
- Verified zero-error production build (`tsc && vite build`).
- Multi-container runtime health check.

### Phase 9: Master Dynamic Multilingual Platform [COMPLETED]
- Complete three-language support across Amharic (`am` - default), English (`en`), and Afaan Oromoo (`om`).
- Protected entity architecture: Role names strictly in English (`SUPER_ADMIN`, `SUB_ADMIN`, etc.), personal names and submitted texts preserved verbatim.
- Trilingual database entities: 5 official departments and 23 specializations with localized name and description fields.
- Immediate client-side language switching without reload or state loss, synchronized with backend user profile preference (`PUT /users/me`).
- Telegram bot multilingual support (`/language`, `/lang`, and localized keyboards in `am`, `en`, and `om`).
- Automated parity tests enforcing 100% translation key synchronization.

### Phase 10: Complete Role-Based Workflow Verification & Security Hardening [COMPLETED]
- Full verification of all 6 platform roles (`SUPER_ADMIN`, `SUB_ADMIN`, `DEPARTMENT_HEAD`, `DEPUTY_HEAD`, `EXPERT`, `QUESTION_SENDER`).
- Sub Admin privilege containment (blocked from creating, editing, deactivating, or deleting Super Admins or peer Sub Admins).
- Last Super Admin deletion guard (HTTP 400 Bad Request).
- Expert assignment and department isolation (experts restricted to their department or assigned tickets; cross-expert locking enforced).
- Telegram question ingestion endpoint (`POST /questions/telegram`) and ticket lookup ownership verification (`GET /questions/ticket/{ticket_number}` with `telegram_user_id` guard).
- Human-only answering invariant (all triage, assignment, and answering performed by verified human roles).

### Final Milestone: Live Staging Verification & Production Readiness [COMPLETED]
- Pre-flight automated health check script (`scripts/health_check.sh`) verifying all 6 containers, PostgreSQL connectivity, table schemas, official departments, Redis, APIs, and backup storage (15/15 checks passed).
- Real-world database backup and actual clean restoration verified via `scripts/backup_db.sh` and `scripts/restore_db.sh`.
- Live Telegram integration test suite (`backend/tests/test_live_telegram_integration.py`):
  - Ingestion via `POST /api/v1/questions/telegram` -> dashboard visibility -> expert assignment -> answer drafting -> review approval -> answer delivery dispatch.
  - Cross-user privacy isolation: ticket inspection forbidden to non-owners (HTTP 403).
  - Trilingual submission and status lookups (`am`, `en`, `om`).
- Production reverse proxy configuration with HTTPS Nginx (`nginx/production.conf`), Certbot auto-renewal, and `docker-compose.prod.yml`.
- Celery worker background Telegram dispatch with retry and exponential backoff (`backend/app/worker.py`).
- Final automated regression test suite: **51/51 passing tests** (32 backend + 6 bot + 13 frontend).
- Clean production build verified (`tsc && vite build`, 0 errors, 274 kB bundle).

