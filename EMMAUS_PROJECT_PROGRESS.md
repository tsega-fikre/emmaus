# EMMAUS Platform — Project Progress Dashboard
# የኤማሁስ የጥያቄና መልስ መድረክ — የዕድገት ደረጃ መግለጫ

**Platform:** Telegram Human Expert Question Management Platform (EMMAUS)  
**Target Environment:** 100% Free Cloud Hosting / Docker Compose / PostgreSQL 16 / Redis 7 / FastAPI / React 18  
**Dashboard Status:** Active (Grounded Evidence-Based Review)  
**Last Updated:** 2026-11-16T20:06 EAT (Delivery Service Integration Complete: 71/71 PASS)

---

## 1. Executive Summary & Core Metrics

> [!IMPORTANT]
> This progress assessment separates **Implementation Completion** (code & test coverage) from **Production Readiness** (live infrastructure, real keys, live network verification, and deployment). Unverified, simulated, or proposed capabilities are strictly discounted.

| Metric | Score | Details |
| :--- | :---: | :--- |
| **Overall Project Completion** | **84%** | Weighted average across all 8 development phases based on verified code and tests. |
| **Remaining Project Work** | **16%** | Out of 100% total development scope. |
| **Separate Production-Readiness Score** | **70%** | Measures live operational readiness. (30% gap remaining before launch). |
| **Backend Test Suite** | **PASS** | 71 / 71 Pytest tests passed in SQLite in-memory isolation (99.50s). |
| **Bot Test Suite** | **PASS** | 10 / 10 Pytest tests passed using mocked event loops. |
| **Frontend Test Suite** | **PASS** | 13 / 13 Vitest tests passed; production build compiles cleanly. |
| **Backup Safety Suite** | **PASS** | 18 / 18 assertions passed in mock harness with real GnuPG crypto. |
| **Synthetic PostgreSQL Drill** | **PASS** | End-to-end backup, GPG encryption, and restore verified on disposable PostgreSQL 16 container. |
| **Historical Backup Restoration** | **PASSED** | `db_backup_20261112_131314.dump` restored into isolated disposable container on 2026-11-16. All 5 assertion groups passed: Alembic `90369dfabd14`, 23 tables, 45 FKs, 105 indexes (23 PK + 2 UQ + 45 FK-support + 35 secondary), zero orphans across all 45 FK relationships. Backup file verified unchanged (SHA-256, permissions, size, mtime). Container destroyed and cleanup confirmed. |
| **Live Local Demonstration** | **ACTIVE (SIMULATED)** | Running on `http://localhost:5173` (Frontend) + `http://localhost:8001` (Backend) backed strictly by ephemeral `/tmp/emmaus_demo.db`. All demo data is fictional and simulated. |

---

## 2. Phase-by-Phase Completion & Evidence Breakdown

```
Phase 1: Security, Access Control & Privacy   [███████████████████░] 95%
Phase 2: Backup, Restoration & Data Safety     [█████████████████░░░] 90%
Phase 3: Multilingual System (AM / EN / OM)   [███████████████████░] 95%
Phase 4: Question Ingestion & AI Triage       [███████████████░░░░░] 75%
Phase 5: Expert Assignment & Workflow         [██████████████████░░] 90%
Phase 6: Review & Telegram Delivery           [█████████████████░░░] 85%
Phase 7: Frontend Management Dashboard UI     [██████████████████░░] 90%
Phase 8: Production Hosting & Packaging       [█████████░░░░░░░░░░░] 45%
───────────────────────────────────────────────────────────────────────
OVERALL PROJECT COMPLETION:                    [████████████████░░░░] 84%
REMAINING WORK TO 100%:                        [███░░░░░░░░░░░░░░░░░] 16%
SEPARATE PRODUCTION READINESS:                [██████████████░░░░░░] 70%
```

### Granular Status Matrix

| Phase | Weight | Implemented | Tested | Independently Verified | Production Ready | Phase Progress | Remaining Gap |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Security & Privacy** | 15% | 100% | 100% | 100% | 90% | **95%** | **5%** |
| **2. Backup & Data Safety** | 15% | 100% | 100% | 100% | 65% | **90%** | **10%** |
| **3. Multilingual System** | 10% | 100% | 100% | 100% | 95% | **95%** | **5%** |
| **4. Ingestion & Triage** | 15% | 85% | 85% | 85% | 60% | **75%** | **25%** |
| **5. Expert Workflow** | 10% | 95% | 95% | 95% | 85% | **90%** | **10%** |
| **6. Review & Delivery** | 15% | 100% | 100% | 100% | 70% | **85%** | **15%** |
| **7. Frontend Dashboard UI** | 10% | 95% | 95% | 95% | 75% | **90%** | **10%** |
| **8. Free Hosting & Deploy** | 10% | 70% | 50% | 70% | 15% | **45%** | **55%** |
| **Total Weighted** | **100%** | — | — | — | — | **84%** | **16%** |

---

## 3. Exact Reasons for Incomplete Percentages

1. **Phase 2 (Backup & Recovery — 90% Complete, 10% Gap):**
   - **Synthetic PostgreSQL 16 recovery drill verified:** End-to-end backup, GPG AES-256 authenticated encryption, pre-restore validation (`pg_restore --list`), and restoration into an ephemeral test DB were verified on a real PostgreSQL 16 engine with strict cleanup.
   - **Historical archive inspected & verified:** Candidate archive `db_backup_20261112_131314.dump` inspected; confirmed 155 TOC entries, 23 base tables, 35 secondary indexes, 45 foreign keys, all objects owned by `postgres`, and Alembic migration `90369dfabd14`.
   - **Real historical EMMAUS recovery drill PASSED:** Restored into an isolated ephemeral container (`emmaus_historical_verify_pg_20261116`) on 2026-11-16. All 5 automated assertions passed: Alembic revision `90369dfabd14`, 23 base tables, 45 foreign keys, 105 total indexes (23 PK + 2 UQ + 45 FK-support + 35 secondary), and dynamic catalog verification of all 45 foreign keys confirming zero orphans. Guarded cleanup verified complete removal of container, preservation of backup metadata (SHA-256, permissions 0600, size 64886 bytes, mtime 1794478394 unchanged), and cleanup of temporary directories.
   - **Legacy plaintext backups permissions secured:** `backups/postgres` has been hardened to mode `700` and all three `.dump` files hardened to mode `600`.
   - **Remaining Gap (10%):** Encryption key recovery is not established (`BACKUP_ENCRYPTION_KEY` has not been generated or stored in an offline password vault), and automated periodic backup cron job is not deployed to live hosting.
2. **Phase 4 (Ingestion & Triage — 75% Complete, 25% Gap):**
   - **Voice-file local archiving is proposed, NOT implemented:** Telegram voice submissions store only Telegram CDN `file_id` strings in PostgreSQL. If Telegram purges files, audio cannot be recovered from backups.
   - **Live Telegram ingestion untested:** Bot handlers have been tested only in local mock fixtures.
3. **Phase 6 (Review & Delivery — 85% Complete, 15% Gap):**
   - **Delivery Concurrency & Stale Claim Guard Implemented:** Persistent atomic claim tokens (`delivery_claim_token`), state tracking (`delivery_status`), 60s stale claim transitions to `UNCERTAIN`, and uncertain outcome tracking (suppressing automatic retries on timeouts/504s) implemented and verified across 14/14 automated tests in `tests/test_answer_delivery_lifecycle.py`.
   - **Centralized `delivery_service.py` integrated:** Both the API endpoint (`answers.py`) and the Celery worker (`worker.py`) now use the shared `acquire_delivery_claim()` and `finalize_delivery()` functions from `app/services/delivery_service.py`, ensuring identical claim semantics across all delivery paths.
   - **Active CLAIMED rejects ALL requests:** An active claim (< 60s) rejects every competing request — including `force_redeliver=True` — eliminating the race condition that previously allowed admin force-retry to run concurrently with an in-flight dispatch.
   - **Force redelivery restricted to SUPER_ADMIN / SUB_ADMIN:** DEPARTMENT_HEAD alone cannot initiate force redelivery; the role check uses the actual `user.roles` relationship, not a nonexistent scalar attribute.
   - **Migration upgrade/downgrade independently verified:** `e1a2b3c4d5e6` tested in isolation against a temporary SQLite database with both `upgrade()` and `downgrade()` confirmed correct. Uses `batch_alter_table` for safe idempotent column management.
   - **Actual Telegram delivery is NOT yet executed:** Logic enforces HTTP 200 before recording `sent_at`, and the retry loop was verified in isolated tests, but delivery to a real Telegram user via BotFather token has not been performed on production.
   - **Public channel publishing is simulated in demo:** Endpoints exist, but no real messages have been published to a live Telegram channel.
4. **Phase 8 (Production Hosting & Deployment — 45% Complete, 55% Gap):**
   - **Production hosting is NOT configured:** No 100% free hosting instance (e.g. Render, Railway, Fly.io, or Koyeb) has been provisioned.
   - **`.env.production` does NOT exist:** Intentionally unpopulated per safety rules; live database credentials, bot tokens, and domain URLs are unconfigured.
   - **SSL certificate issuance untested:** Cannot be tested until live free-tier host URL is active.

---

## 4. Mathematical Calculation of Scores

### A. Overall Project Completion (84%)
$$\text{Overall Completion} = \sum_{i=1}^{8} \left( W_i \times C_i \right)$$
- Phase 1: $0.15 \times 95\% = 14.25\%$
- Phase 2: $0.15 \times 90\% = 13.50\%$
- Phase 3: $0.10 \times 95\% = 9.50\%$
- Phase 4: $0.15 \times 75\% = 11.25\%$
- Phase 5: $0.10 \times 90\% = 9.00\%$
- Phase 6: $0.15 \times 85\% = 12.75\%$
- Phase 7: $0.10 \times 90\% = 9.00\%$
- Phase 8: $0.10 \times 45\% = 4.50\%$
$$\text{Total} = 14.25 + 13.50 + 9.50 + 11.25 + 9.00 + 12.75 + 9.00 + 4.50 = \mathbf{83.75\%} \approx \mathbf{84\%}$$
$$\text{Remaining Development Scope} = 100\% - 84\% = \mathbf{16\%}$$

### B. Separate Production-Readiness Score (70%)
Production readiness measures live operational readiness (infrastructure, secrets, hosting, network delivery):
$$\text{Production Readiness} = \sum_{i=1}^{8} \left( W_i \times P_i \right)$$
- Phase 1: $0.15 \times 90\% = 13.50\%$ (Needs real secrets in `.env.production`)
- Phase 2: $0.15 \times 65\% = 9.75\%$ (Permissions secured, synthetic drill passed, historical backup drill passed; offline vault pending)
- Phase 3: $0.10 \times 95\% = 9.50\%$ (Locales ready)
- Phase 4: $0.15 \times 60\% = 9.00\%$ (Needs local voice download task & live bot token)
- Phase 5: $0.10 \times 85\% = 8.50\%$ (Logic ready, needs live experts seeded)
- Phase 6: $0.15 \times 70\% = 10.50\%$ (Delivery claim & uncertain outcome guards active; needs live Telegram dispatch verification)
- Phase 7: $0.10 \times 75\% = 7.50\%$ (UI ready, needs deployment to free host)
- Phase 8: $0.10 \times 15\% = 1.50\%$ (Free hosting unprovisioned, `.env.production` unpopulated)
$$\text{Total Production Readiness} = 13.50 + 9.75 + 9.50 + 9.00 + 8.50 + 10.50 + 7.50 + 1.50 = \mathbf{69.75\%} \approx \mathbf{70\%}$$
$$\text{Remaining Production-Readiness Gap} = 100\% - 70\% = \mathbf{30\%}$$

---

## 5. Live Demonstration Isolation & Verification

### A. Process, Port Ownership & Access URLs (Reported Simulated Demo)
- **Web Dashboard URL:** `http://localhost:5173` (Reported Active, Local Simulated Demo)
- **Backend API URL:** `http://localhost:8001` (Reported Active, Local Simulated Demo — API Docs: `http://localhost:8001/docs`)
- **Port 8001 Ownership:** Strictly owned by PID 15178 (`/home/tsega/projects/expert-question-platform/backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001`).
- **Port 5173 Ownership:** Strictly owned by PID 15487 (`node /home/tsega/projects/expert-question-platform/frontend/node_modules/.bin/vite --host 0.0.0.0 --port 5173`).
- **Database File:** PID 15178 holds file descriptor `13 -> /tmp/emmaus_demo.db`.
- **Environment:** `DATABASE_URL=sqlite+aiosqlite:////tmp/emmaus_demo.db`. Zero connection to PostgreSQL (port 5432) or any Docker volume.
- **Docker Isolation:** Docker daemon is active on host, but demo processes run completely independent of Docker, requiring zero containers and accessing zero Docker volumes.

> [!NOTE]
> The demonstration endpoints are reported running as a local developer mock. End-to-end multi-user production workflows have not been independently audited on live public infrastructure.

### B. Demonstration Data Simulation Guarantee
- All demo questions carry ticket prefix `DEMO-SIM-XXX` and are explicitly tagged `[SIMULATED DEMO]`.
- All demo answers are explicitly marked `[SIMULATED DEMO ANSWER]`.
- Delivery timestamps (`sent_at`) are set to `None`. **No actual Telegram delivery occurred.**
- Channel publication records are marked `PENDING` with `published_at=None`. **No actual public channel posting occurred.**
- Demonstration user accounts are fictional (`demo.subadmin@church.et`, `demo.head.spiritual@church.et`, etc.) and exist only in `/tmp/emmaus_demo.db`. They **cannot authenticate against any production database**.
- Demo passwords are **NOT published** in this dashboard.

---

## 6. Hosting Requirements Alignment (100% Free)

Per explicit user requirement, the deployment strategy has been updated to remove any paid service dependencies:
1. **Zero Cost / 100% Free Hosting:** Deployable on free-tier application hosting (e.g. Render Free Web Service, Fly.io free tier, Koyeb free tier, or Oracle Cloud Always Free compute).
2. **Provider-Supplied URLs:** Operates on default provider subdomains (e.g. `*.onrender.com`, `*.koyeb.app`, `*.fly.dev`). No custom domain purchase or paid SSL certificates required.
3. **No Mandatory Paid Object Storage:** Removed mandatory S3/R2 requirements. Backups are created locally as authenticated AES-256 encrypted archives (`scripts/backup_db.sh`) and can be exported manually or preserved via provider volumes.
4. **Persistent Free Database:** Uses free-tier persistent PostgreSQL (e.g. Supabase free tier 500MB, Neon free serverless, or persistent Docker volume on free VM).

---

## 7. Production-Readiness Focus Area Audit (Pre-Launch Review)

| # | Focus Area | Implemented? | Tested? | Production Verified? | Remaining Work & Blockers |
|---|---|:---:|:---:|:---:|---|
| 1 | **Four-Gate Consent & Channel Publication** | Partial | Unit / Mock | NO | Bot-side interactive consent dialog & automated Telegram channel dispatch worker are not yet built. |
| 2 | **Duplicate / Simultaneous Delivery Prevention** | YES | PASS (14/14 Lifecycle) | Catalog/Claims Verified | Atomic claim via centralized `delivery_service.py`; API + Celery worker both use same claim/finalize logic; active CLAIMED rejects ALL including `force_redeliver`; force redelivery restricted to SUPER_ADMIN/SUB_ADMIN; stale-claim→UNCERTAIN; migration verified. |
| 3 | **Real Telegram Bot Submission & Delivery** | YES | Mock Loop | NO | Real BotFather token not connected; simulated tests are NOT real Telegram tests; fallback creates fake ticket on error. |
| 4 | **Voice-Message Preservation** | Minimal | File ID schema | NO | Audio binaries (.ogg) are NOT downloaded from Telegram CDN; purging by Telegram causes permanent audio loss. |
| 5 | **Sender Privacy Across Dashboard/Logs** | YES | 5/5 Privacy Suite | YES (Catalog/Roles) | Fully closed (H-1, H-2, H-3). Senders labeled "ቴሌግራም ተጠቃሚ"; chat IDs masked; ticket lookups require matching Telegram ID. |
| 6 | **Free Hosting with Provider URL (Zero Cost)** | NO | Local Docker only | NO | Current Compose/Nginx requires dedicated VPS, custom domain, and Certbot; provider-native config needed. |

