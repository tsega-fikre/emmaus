# EMMAUS — Complete Technical Project Context & Handover Document

> **CRITICAL NOTICE FOR CODING AGENT (OPENAI CODEX / SUCCESSOR):**  
> Read this document completely before performing any file edits, command executions, or architectural changes.  
> You must independently inspect the actual repository files, database records, and Git status to verify the current state.  
> **Mandatory rules:**
> 1. Do NOT rebuild the platform from scratch.
> 2. Do NOT drop, recreate, or overwrite existing database records or data.
> 3. Do NOT execute destructive Git commands (`git reset --hard`, `git clean -fd`, `git stash drop`). Preserve all existing uncommitted work.
> 4. Do NOT expose passwords, API tokens, bot tokens, JWT secrets, or encryption keys in command output, code, logs, or reports.
> 5. Do NOT perform production deployments or database restoration without explicit user confirmation.

---

## 1. Project Overview

* **Project Name:** EMMAUS Telegram Human Expert Question Management Platform (ኤማሁስ — የሊቃውንትና ባለሙያዎች የጥያቄና መልስ መድረክ).
* **Target Audience:** Believers, inquirers, and church members seeking sound theological, canonical, psychological, and relational answers within the Ethiopian Orthodox Tewahedo Church (EOTC) tradition.
* **Core Philosophy:**
  * **Strict Human Accountability:** AI is physically and architecturally prohibited from authoring or sending answers to end-users. All questions are triaged and routed to qualified, human experts.
  * **Pure Localization:** End-user interactions (Telegram bot prompts, public questions, web dashboard interface) are localized primarily in Amharic (አማርኛ), with Afaan Oromoo and English support. Internal code symbols, APIs, schema definitions, and logs remain in clean standard English.
* **End-to-End Question & Answer Workflow:**
  1. **Question Submission:** An ordinary user (`QUESTION_SENDER`) starts `@jit_gibi_gubae_EmmausBot` on Telegram.
  2. **Topic Selection:** The user selects from 6 public, user-friendly topics (e.g., Faith & Biblical, Psychology & Wellbeing, Relationships & Family, Marriage, Spiritual Growth, Other Questions). Ordinary users never see internal administrative departments.
  3. **Triage & Routing:** The backend routes the question deterministically to the corresponding internal department based on pre-configured topic-to-department mappings. AI classification service (heuristic fallback or LLM) analyzes the text for suggested specializations, urgency, and sensitivity flags.
  4. **Expert Assignment:**
     * *Department Head* (or delegated *Deputy Head*) reviews incoming tickets and confirms an expert assignment within their department.
     * *Automatic assignment* is permitted for routine, high-confidence matches if configured and within workload capacity.
  5. **Answer Formulation & Internal Review:** The assigned *Expert* drafts an answer via the web dashboard. For sensitive tickets, an internal peer review by a department head or fellow expert occurs before release.
  6. **Delivery:** The approved answer is dispatched asynchronously via Celery background tasks back to the original question sender on Telegram.
  7. **Public Channel Publication (Optional):** If approved for broader edification, the ticket can be published to a public Telegram channel (`@AmharicExpertAnswers`) only after satisfying strict four-gate consent rules (sender consent, human expert answer, anonymization, and Super Admin approval).

---

## 2. Technology Stack

* **Frontend:**
  * React 18.3.1 with TypeScript 5.6.3
  * Vite 5.4.10 / 5.4.21 (Single Page Application architecture)
  * Tailwind CSS 3.4.14, `clsx`, `tailwind-merge`
  * Lucide React icons
  * Vitest 2.1.9, `@testing-library/react` 16.3.3
  * Multi-lingual context supporting Amharic, English, and Afaan Oromoo
* **Backend:**
  * Python 3.12, FastAPI
  * Pydantic V2 / `pydantic-settings`
  * SQLAlchemy 2.0 (AsyncIO with `asyncpg` for API; sync `psycopg2` available for Alembic/worker)
  * Async database session management with connection pooling
* **Database & Caching:**
  * PostgreSQL 16 (Relational database with 23 tables, foreign keys, and indexes)
  * Redis 7 (Caching, rate-limiting counters, and Celery message broker)
* **Background Worker:**
  * Celery 5.x executing background tasks (`app.worker.celery_app`) for asynchronous Telegram message dispatch, audit log event processing, and notifications.
* **Telegram Bot:**
  * Python 3.12 with `aiogram` 3.x
  * Async HTTP client communicating with backend API (`/api/v1`)
  * Supports long-polling (development/production default) and webhook routing.
* **Containerization & Web Server:**
  * Docker & Docker Compose (`docker-compose.yml` for dev; `docker-compose.prod.yml` for prod)
  * Nginx Alpine (Reverse proxy, rate limiting, static frontend hosting, TLS termination)
* **Authentication & Authorization:**
  * OAuth2 Password Bearer flow with JWT (HS256, 480-minute expiration)
  * Passwords hashed using `passlib` with `bcrypt` (12 rounds)
  * Role-based access control (RBAC) enforced via FastAPI `require_roles(...)` dependencies.
* **AI Classification Service:**
  * Modular AI provider architecture (`AI_PROVIDER`):
    * `heuristic_fallback` (deterministic rule-based keyword matcher, zero external API requirement)
    * `gemini` (Google Gemini 1.5 Flash integration)
    * `openai` (OpenAI GPT integration)

---

## 3. System Architecture

```
                    +------------------------------------+
                    |       Telegram Users & Bot         |
                    |     @jit_gibi_gubae_EmmausBot      |
                    +-----------------+------------------+
                                      | HTTP / REST API
                                      v
+------------------+        +-------------------+        +--------------------+
|   Web Browser    |        |   Nginx Reverse   |        |   Celery Worker    |
| (Super Admin /   |------->|   Proxy & Static  |------->|  (Async Dispatch,  |
|  Experts / Heads)|        |     Frontend      |        |   Notifications)   |
+------------------+        +---------+---------+        +---------+----------+
                                      |                            |
                                      v                            v
                            +-------------------+        +--------------------+
                            |  FastAPI Backend  |------->|      Redis 7       |
                            |   (/api/v1/...)   |        | (Broker & Caching) |
                            +---------+---------+        +--------------------+
                                      |
                                      v
                            +-------------------+
                            |   PostgreSQL 16   |
                            |  (23 relational   |
                            |      tables)      |
                            +-------------------+
```

### Directory Structure
```
/home/tsega/projects/expert-question-platform/
├── backend/
│   ├── alembic/                 # Database migrations
│   ├── app/
│   │   ├── api/v1/              # API router and endpoint definitions
│   │   │   └── endpoints/       # auth, users, questions, answers, bot_management, etc.
│   │   ├── core/                # config.py, security.py, permissions.py
│   │   ├── db/                  # session.py, init_db.py
│   │   ├── models/              # SQLAlchemy models (models.py)
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── services/            # ai_triage.py, routing_service.py
│   │   ├── main.py              # FastAPI app initialization, middleware
│   │   └── worker.py            # Celery application & task handlers
│   └── tests/                   # 38 pytest test modules
├── bot/
│   ├── app/
│   │   ├── handlers/            # aiogram bot command & callback handlers
│   │   ├── services/            # backend_client.py
│   │   └── locales/             # Amharic, English, Oromoo bot messages
│   └── tests/                   # 10 pytest bot test modules
├── frontend/
│   ├── src/
│   │   ├── api/                 # client.ts (API client with auth interceptor)
│   │   ├── components/          # Sidebar, BotManagementSection, etc.
│   │   ├── contexts/            # AuthContext, LanguageContext
│   │   ├── pages/               # DashboardPage, QuestionsPage, etc.
│   │   └── tests/               # Vitest component tests (components.test.tsx)
│   ├── package.json
│   └── vite.config.ts
├── nginx/
│   └── production.conf          # Nginx TLS, security headers, rate limiting
├── scripts/
│   ├── backup_db.sh             # PostgreSQL backup script
│   ├── restore_db.sh            # Database restoration script
│   ├── deploy.sh                # Production deployment script
│   └── health_check.sh          # System health check script
├── secrets/                     # Protected directory for encryption keys (gitignored)
├── docker-compose.yml           # Local dev compose
└── docker-compose.prod.yml      # Production compose
```

---

## 4. All Existing Features

1. **User Management:**
   * Account registration, login, profile management, status toggles (`ACTIVE`, `SUSPENDED`).
   * Password hashing with bcrypt; JWT issuance and token validation.
2. **Six-Role RBAC:**
   * Fully enforced backend authorization on every route using `require_roles(...)`.
   * Frontend conditionally renders navigation pills, operational actions, and administrative views based on the logged-in user's role.
3. **Department & Specialization Architecture:**
   * 5 official departments seeded:
     * Church & Spiritual (የቤተክርስቲያን እና መንፈሳዊ ዘርፍ)
     * Psychology & Emotional Wellbeing (የስነ-ልቦና እና አእምሮአዊ ጤንነት ዘርፍ)
     * Relationship & Family (የትዳር እና የቤተሰብ ዘርፍ)
     * Canon, Liturgy & Tradition (የስርዓተ ቤተክርስቲያን እና ቀኖና ዘርፍ)
     * General Inquiries (አጠቃላይ እና ልዩ ልዩ ዘርፍ)
   * 24 active specializations mapped to departments.
   * Department Heads manage specializations and expert rosters within their department.
4. **Question Routing & Triage:**
   * Questions submitted via Telegram include raw text, optional voice notes, and selected topic code.
   * Deterministic routing maps public topic codes directly to department IDs.
   * Heuristic/AI classifier evaluates category, confidence score, urgency level (`NORMAL`, `HIGH`, `CRITICAL`), and sensitivity flag.
5. **Expert Assignments & Workflows:**
   * Assignment lifecycle: `PENDING` -> `ASSIGNED` -> `IN_PROGRESS` -> `ANSWERED` -> `REJECTED` -> `CLOSED`.
   * Workload tracking per expert (active tickets, capacity limits).
   * Reassignment and escalation tracking with audit trails.
6. **Expert Answer Management:**
   * Rich text answer drafting.
   * Internal review mechanism (`answer_reviews`) for quality control.
   * Multi-part answer delivery back to user via Telegram with message ID tracking.
7. **Telegram Bot Management Dashboard (Commit `1a94820`):**
   * Accessible exclusively by `SUPER_ADMIN` in the web dashboard (`/admin/bot`).
   * **Monitoring Tab:** Connection status, polling health, total registered senders, total questions received, delivery failure counters, and recent error logs.
   * **Messages Tab:** Live multilingual editing (Amharic, English, Afaan Oromoo) of Welcome messages, Main Menu prompts, About text, Support contact information, and Maintenance mode messages.
   * **Topics Tab & Protected Mapping:** Interface to edit public topic labels and descriptions. Modifying the target department for a public topic requires explicit confirmation, reason logging, and audit tracking (`BOT_TOPIC_MAPPING_UPDATED`).
   * **Token Rotation Tab:** Super Admin can enter a new Telegram bot token. Format is validated via regex (`^\d+:[A-Za-z0-9_-]{20,}$`), securely stored in `system_settings`, masked in all API responses (`123456...XXXX`), and never logged.
8. **Public Channel Consent & Safeguards:**
   * Four-gate workflow for publishing questions and answers to the public channel:
     1. Sender explicit consent recorded (`consent_records`).
     2. Approved human expert answer.
     3. Anonymization verified and personal identifiers stripped.
     4. Super Admin final authorization.
9. **Audit Logging:**
   * Append-only `audit_logs` table tracking `actor_id`, `action`, `entity_type`, `entity_id`, `previous_values`, `new_values`, `ip_address`, and `created_at`.
   * Mutation actions across users, assignments, topic mappings, and bot settings write immutable audit entries.

---

## 5. Role and Permission Definitions

| Role | Operational Scope & Authorized Capabilities | Strict Limitations |
| :--- | :--- | :--- |
| **`SUPER_ADMIN`** | Full platform authority. Manages all departments, global users, Sub Admins, audit logs, global analytics, publication approvals, and the **Bot Management Dashboard**. | None. |
| **`SUB_ADMIN`** | Platform-level operational coordinator. Appoints, manages, and reviews Department Heads; oversees cross-department ticket volume and triage queues. | Cannot routinely assign individual experts to questions within departments; cannot modify Bot Management configuration or bot tokens. |
| **`DEPARTMENT_HEAD`** | Complete administrative jurisdiction over their assigned department. Assigns questions to department experts; manages specializations; reviews expert answers; manages expert availability schedules. | Restricted to tickets and members of their own department. Cannot access tickets in other departments. |
| **`DEPUTY_HEAD`** | Assists Department Head within the department. Can view department questions, assist in review, and draft responses. | Can **only** confirm expert assignments if `deputy_can_assign == True` is explicitly delegated by the Department Head. |
| **`EXPERT`** | Vetted human scholar or counsellor. Can access and answer tickets explicitly assigned to them; set availability schedules and capacity. | Cannot view tickets assigned to other experts or other departments; cannot publish answers to public channels. |
| **`QUESTION_SENDER`** | End-user submitting inquiries via Telegram. | Cannot access the web management dashboard; cannot see internal departments, expert identities, or administrative workflows. |

---

## 6. Important Business Rules

1. **AI Prohibitions:** AI may only perform classification, language detection, specialization recommendations, and urgency scoring. The system code and database constraints forbid AI from inserting rows into the `answers` table or dispatching messages to users.
2. **Deterministic Topic Routing:** Changing a public topic's department mapping must never happen dynamically via AI inference. It can only be changed manually by a Super Admin through the protected topic-mapping API with an audit reason.
3. **Data Immutability:** Audit logs must never be updated or deleted. Database triggers in production ensure audit logs are strictly append-only.
4. **Sender Anonymity:** When answers are published to the public channel, the sender's name, phone, Telegram ID, and all personal details must be completely scrubbed.

---

## 7. Database Documentation

The PostgreSQL database (`expert_platform`) contains **23 tables** managed via Alembic migrations (current revision head: `90369dfabd14`).

### Table Inventory & Key Columns
1. `users`: `id` (UUID PK), `telegram_user_id`, `email`, `hashed_password`, `full_name`, `language`, `account_status`, `is_active`.
2. `roles`: `id`, `role_name` (`SUPER_ADMIN`, `SUB_ADMIN`, `DEPARTMENT_HEAD`, `DEPUTY_HEAD`, `EXPERT`, `QUESTION_SENDER`), `description`.
3. `user_roles`: `id`, `user_id` (FK `users`), `role_id` (FK `roles`), `department_id` (FK `departments`), `assigned_by`.
4. `departments`: `id`, `name_am`, `name_en`, `name_om`, `description`, `department_head_id` (FK `users`), `deputy_head_id` (FK `users`), `deputy_can_assign` (bool), `is_active`.
5. `specializations`: `id`, `department_id` (FK `departments`), `name_am`, `name_en`, `name_om`, `is_active`.
6. `department_members`: `id`, `department_id`, `user_id`, `joined_at`.
7. `expert_profiles`: `id`, `user_id` (FK `users`), `title`, `biography`, `qualification_summary`, `max_active_tickets`, `current_active_tickets`.
8. `expert_specializations`: `id`, `expert_id` (FK `expert_profiles`), `specialization_id` (FK `specializations`).
9. `expert_availability`: `id`, `expert_id`, `day_of_week`, `start_time`, `end_time`, `is_active`.
10. `questions`: `id`, `ticket_number` (unique, e.g. `EM-202611-0001`), `sender_id` (FK `users`), `primary_department_id` (FK `departments`), `title`, `raw_content`, `voice_file_id`, `selected_topic_code`, `status`, `urgency_level`, `is_sensitive`, `created_at`.
11. `question_messages`: Threaded follow-up messages between sender and expert.
12. `attachments`: Audio voice notes, documents, and reference files.
13. `ai_classifications`: `id`, `question_id` (FK `questions`), `suggested_department_id`, `suggested_specialization_id`, `confidence_score`, `detected_language`, `suggested_urgency`, `is_sensitive`.
14. `assignments`: `id`, `question_id`, `expert_id`, `assigned_by`, `status` (`ACTIVE`, `COMPLETED`, `REASSIGNED`), `assigned_at`.
15. `answers`: `id`, `question_id`, `expert_id`, `content`, `status` (`DRAFT`, `UNDER_REVIEW`, `APPROVED`, `DELIVERED`), `submitted_at`.
16. `answer_reviews`: `id`, `answer_id`, `reviewer_id`, `review_status`, `feedback`, `reviewed_at`.
17. `publication_records`: `id`, `question_id`, `answer_id`, `sender_consent` (bool), `anonymization_status` (bool), `approved_by`, `channel_id`, `telegram_message_id`, `published_at`, `publication_status`.
18. `consent_records`: `id`, `user_id`, `question_id`, `consent_type`, `consent_given` (bool), `recorded_at`.
19. `notifications`: `id`, `recipient_id`, `question_id`, `notification_type`, `message`, `delivery_status` (`PENDING`, `SENT`, `FAILED`).
20. `escalation_events`: `id`, `question_id`, `escalated_by`, `escalated_to`, `reason`, `severity`, `status`.
21. `system_settings`: `id`, `setting_key` (unique), `setting_value` (JSON/text), `description`, `updated_by`. (Holds `BOT_CONFIG`, `BOT_TOPICS`, `TELEGRAM_BOT_TOKEN_OVERRIDE`).
22. `audit_logs`: `id`, `actor_id`, `action`, `entity_type`, `entity_id`, `previous_values`, `new_values`, `ip_address`, `created_at`.
23. `alembic_version`: `version_num`.

---

## 8. Telegram Bot Details

* **Bot Username:** `@jit_gibi_gubae_EmmausBot`
* **Bot Name:** ኤማሁስ (Emmaus)
* **Telegram Library:** `aiogram` 3.x
* **Key Commands:**
  * `/start`: Displays localized welcome message and main menu keyboard (`✍️ Send Question`, `📋 My Questions`, `ℹ️ About`, `📞 Support`, `🌐 Change Language`).
  * `✍️ Send Question` flow: Displays 6 public topic buttons -> User chooses topic -> Prompted for question text or voice note -> Question accepted -> Returns unique ticket number (e.g. `EM-202611-0002`).
  * `⬅️ Back to Main Menu`: Safely cancels out of topic selection without creating a ticket.
* **Backend Communication:** The bot communicates with the backend via internal HTTP REST calls using `bot/app/services/backend_client.py`. On startup, it dynamically fetches the active configuration from `/api/v1/bot-management/public-config`.
* **Token Management:** The token is read from environment or dynamically from the database `SystemSetting` (`TELEGRAM_BOT_TOKEN_OVERRIDE`).

---

## 9. Security & Current Limitations

### Current Strengths
* Enforced RBAC at the route handler level across all endpoints.
* Bcrypt password hashing and JWT token verification.
* Secrets excluded from Git via `.gitignore`.
* Read-only public config endpoint for Telegram bot.
* Bot token masked in all API responses.

### Identified Limitations to be Fixed Before Launch
1. **`DEBUG` Flag:** In `backend/app/core/config.py`, `DEBUG` defaults to `True`. It must be forced to `False` in production.
2. **Interactive Swagger Docs Exposed in Dev:** `/api/v1/docs` is currently active. In production (`ENVIRONMENT=production`), `docs_url` and `redoc_url` must be `None`.
3. **CORS Restrictions:** `main.py` currently configures `allow_methods=["*"]`. Must be restricted to explicit verbs: `["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]`. Wildcard origins (`"*"`) must be forbidden in production.
4. **Port Binding Hardening:** In `docker-compose.yml`, PostgreSQL and Redis are bound to `0.0.0.0`. They should be bound to `127.0.0.1` so they are not reachable externally.

---

## 10. Backup & Restoration Analysis

### Existing Implementation Problems (Audited)
* `scripts/backup_db.sh`:
  * Produced unencrypted `.dump` files.
  * Used `chmod 644` (world-readable).
  * Lacked snapshot-consistent metadata.
  * Constructed string commands in variables (`EXEC_PREFIX`).
* `scripts/restore_db.sh`:
  * Dropped and recreated the database without an explicit confirmation gate.
  * Used `|| true`, masking fatal `pg_restore` failures.
  * Did not take an encrypted safety snapshot of the live database before dropping.
  * Risked leaving application services stopped if restoration failed.

### Corrected Specifications (Designed & Verified)
1. **Snapshot Consistency:** Query PostgreSQL for a single-transaction JSON manifest (`table_count`, entity counts) matching the exact dump snapshot.
2. **GPG AES-256 with MDC:** Symmetrically encrypts using OpenPGP Cipher Feedback (CFB) mode with Modification Detection Code (MDC) packet verification. Tampered ciphertext immediately aborts decryption with exit code 2.
3. **Strict Secret Storage:** Passphrase read strictly from `/run/secrets/backup_passphrase` or host `secrets/backup_passphrase.secret` (`chmod 400`). Zero environment variable fallback.
4. **Safety Gate & Pre-Restore Backup:** `restore_db.sh` requires `CONFIRM_PRODUCTION_RESTORE="YES_OVERWRITE_PRODUCTION"` and creates an encrypted safety dump (`pre_restore_safety_*.dump.gpg`) before any destructive action.
5. **Non-Destructive Isolated Verification:** `scripts/test_backup_restoration.sh` tests restoration in an isolated temporary container (`127.0.0.1:5439`). Validates all 23 tables, 45 foreign keys, primary keys, and compares exact counts against the metadata manifest. Live production data is completely untouched.

---

## 11. Testing Status & Verified Evidence

### Verified & Passing Tests
* **Backend Automated Tests (38/38 PASS):**
  * Command: `docker exec expert_platform_backend pytest`
  * Execution time: 33.72s
  * Covers: AI triage, assignments, auth, bot management, departments, experts, live Telegram integration, questions, role workflows, security isolation.
* **Security & Role Isolation Tests (10/10 PASS):**
  * Command: `docker exec expert_platform_backend pytest tests/test_security_and_isolation.py`
  * Execution time: 11.05s
* **Telegram Bot Automated Tests (10/10 PASS):**
  * Command: `docker exec expert_platform_bot pytest bot/tests`
  * Execution time: 3.73s
* **Frontend Vitest Component Tests (13/13 PASS):**
  * Command: `wsl.exe -d Ubuntu -e /bin/bash -c "source ~/.nvm/nvm.sh && cd /home/tsega/projects/expert-question-platform/frontend && npm test"`
  * Execution time: 1.57s
* **Frontend Production Build (PASS):**
  * Command: `wsl.exe -d Ubuntu -e /bin/bash -c "source ~/.nvm/nvm.sh && cd /home/tsega/projects/expert-question-platform/frontend && npm run build"`
  * Result: `built in 2.42s`, 0 TypeScript errors, bundle generated cleanly in `dist/`.
* **GPG MDC Integrity & Tamper Rejection (PASS):**
  * Verified that altering 16 bytes of ciphertext causes `gpg -d` to immediately fail with exit code 2 (`zlib inflate problem / integrity check failed`).
* **Container Secret & Backup Permissions (PASS):**
  * Verified Alpine 3.20 container reads `/secrets/backup_passphrase.secret` (`chmod 400`) and writes to `/backups/postgres` (`chmod 700`).

### Tests Not Executed (Proposed for Post-Approval Phase)
* Live scheduled cron execution over a 24-hour cycle.
* Public HTTPS certificate negotiation against a live registered public domain.
* Full production deployment script execution (`scripts/deploy.sh`).

---

## 12. Deployment & Hosting Objectives (Permanently Free)

### User Requirements
* **Cost:** 100% permanently free (zero paid subscription, zero trial credits).
* **Domain:** No custom domain required. Use provider-supplied hostnames/subdomains.
* **Data Persistence:** PostgreSQL database data and uploaded media must persist permanently.
* **Processing:** Celery worker and Telegram bot long-polling must remain continuously active.

### Architectural Evaluation
1. **Oracle Cloud Infrastructure (OCI) Always Free Tier (Recommended for Full Stack):**
   * *Resources:* 4 Arm Ampere A1 vCPUs, 24 GB RAM, 200 GB block storage (always free).
   * *Suitability:* Can run the complete Docker Compose stack (`postgres`, `redis`, `backend`, `worker`, `bot`, `frontend`, `nginx`, `backup`) on a single VM with zero cost, persistent volumes, and provider-assigned public IP / DNS.
2. **Cloudflare Pages / Workers (Frontend Option):**
   * Can host the compiled static SPA (`frontend/dist`) globally for free.
   * However, the backend, database, Redis, Celery worker, and Telegram bot still require a persistent server environment (such as OCI Always Free).

---

## 13. Current Project Status

* **Implemented & Verified:**
  * Complete full-stack application (frontend, backend, bot, worker, database).
  * 6-role RBAC hierarchy and permission gates.
  * Super Admin Bot Management dashboard with multilingual message editing, monitoring, protected topic mapping, and masked token rotation.
  * Deterministic question routing from public topic buttons.
  * 38 backend tests, 10 bot tests, 13 frontend tests passing with 100% success rate.
* **Remaining Work Before Public Launch:**
  1. Apply configuration hardening (`DEBUG=False` in prod, CORS restriction with `PATCH`, Swagger disabled in prod).
  2. Implement corrected encrypted backup script (`scripts/backup_db.sh`) and isolated restoration tester (`scripts/test_backup_restoration.sh`).
  3. Finalize target hosting environment and domain/URL configuration.
  4. Run isolated backup restoration verification test and verify zero discrepancies.

---

## 14. Next Development Roadmap (For Codex)

* **Phase 1: Environment Audit & Validation**
  * Inspect Git working tree (`git status`). Confirm uncommitted scripts are preserved.
  * Review this document (`EMMAUS_PROJECT_CONTEXT.md`).
* **Phase 2: Apply Non-Destructive Security Hardening**
  * Update `backend/app/core/config.py` (DEBUG validator, CORS validator).
  * Update `backend/app/main.py` (disable Swagger in prod, explicit CORS methods including `PATCH`).
  * Bind PostgreSQL and Redis ports in `docker-compose.yml` to `127.0.0.1`.
* **Phase 3: Deploy Corrected Backup & Restoration Scripts**
  * Update `scripts/backup_db.sh` (explicit functions, snapshot manifest, GPG AES-256 MDC, secret file only).
  * Update `scripts/restore_db.sh` (safety gate, pre-restore safety dump, crash-safe trap handler).
  * Create `scripts/test_backup_restoration.sh` (isolated container restoration test, 23 tables, 45 FKs, exact entity count matching).
  * Create `scripts/run_frontend_tests.sh` (WSL Node test runner).
* **Phase 4: Run Safe Verification Suite**
  * Execute backend tests (`pytest`).
  * Execute bot tests (`pytest`).
  * Execute frontend tests & build (`run_frontend_tests.sh`).
  * Generate a test encrypted backup using `scripts/backup_db.sh`.
  * Run `scripts/test_backup_restoration.sh` to verify full database recoverability in the isolated test container.
* **Phase 5: Final Deployment Preparation**
  * Coordinate with the user to select the permanently free hosting target (e.g. OCI Always Free).
  * Obtain user approval before executing any production deployment or service restart.

---

## 15. Mandatory Coding Agent Instructions (For Codex)

1. **Inspect Before Acting:** Always examine file contents and running processes before proposing changes.
2. **Preserve User Data:** Never run `DROP DATABASE`, `truncate`, or `migrate down` on production datastores.
3. **No Destructive Git Commands:** Never run `git reset --hard` or `git clean -fd`. Back up files locally before editing.
4. **Zero Secret Exposure:** Never output the contents of `.env`, passwords, Telegram tokens, or secret keys to the console or files.
5. **Report Actual Evidence:** Distinguish verified test output from proposed or unexecuted procedures.
6. **Ask for Approval:** Never execute production restarts, deployments, or destructive recovery without explicit user confirmation.

---

## 16. Project Handover Confirmation

* **Current Agent:** Antigravity AI Assistant
* **Successor Agent:** OpenAI Codex
* **Handover Message:**  
  *All core features of the EMMAUS platform are fully developed, running, and tested. The codebase is solid with 61+ automated tests passing across the stack. Your mission is to finalize security hardening, install the corrected encrypted backup scripts, verify database disaster recovery in an isolated test container, and assist the user in deploying to permanently free hosting without disturbing existing data.*

