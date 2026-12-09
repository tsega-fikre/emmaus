# EMMAUS Platform — Disaster Recovery, Backup & Restore Runbook
# የውሂብ ምትኬ፣ መልሶ ማግኛ እና ድንገተኛ አደጋ አያያዝ መመሪያ

**Platform:** EMMAUS Expert Question Platform (Telegram Human Expert Question Management Platform)  
**Target Architecture:** Docker Compose / PostgreSQL 16 (Alpine) / Redis 7 / FastAPI / Aiogram 3  
**Security Standard:** Authenticated AES-256 Encryption (OpenPGP MDC), Zero Error Masking, Strict Permission Boundary (`umask 077`)  
**Last Revised:** 2026-11-16 (Phase 2 Hardening)

---

## 1. Overview, Scope & RPO/RTO Targets

The EMMAUS Platform maintains strictly confidential pastoral, spiritual, and counselling records. Safeguarding data confidentiality, cryptographic integrity, and uninterrupted business continuity is paramount.

### A. RPO and RTO Targets
- **Recovery Point Objective (RPO):** < 1 hour (daily automated full backups, hourly transaction logs where configured).
- **Recovery Time Objective (RTO):** < 30 minutes (tested automated recovery script).

### B. What is Included in Backups
1. **PostgreSQL Relational Data:**
   - Full schema, table definitions, sequences, indexes, and constraints.
   - All 23 relational domain entities: `questions`, `answers`, `users`, `departments`, `specializations`, `assignments`, `reviews`, `audit_logs`, `system_settings`, `attachments`, `ai_classifications`, `tags`, etc.
   - `alembic_version` migration state to guarantee schema parity.
   - Transactionally consistent point-in-time custom archive (`pg_dump -F c -b`).
2. **Media Attachments (`scripts/backup_media.sh`):**
   - User uploaded documents and media files in `backend/media` preserving directory structure, permissions, and timestamps.
   - *Note on Telegram voice notes:* Voice submissions received through Telegram store Telegram's server `file_id` in `questions.attachment_reference`. Local attachments uploaded through the web API reside in `backend/media`.

### C. What is NOT Included (Handled Separately)
- **Redis In-Memory State:** Rate limit counters and Celery transient queue locks. If Redis is lost, task queues are restarted cleanly; persistent task records are in PostgreSQL.
- **PostgreSQL Cluster Globals:** Global roles outside the database (the platform operates using the configured database user).

---

## 2. Cryptographic Security, Permissions & Key Management

### A. Permission Isolation (`umask 077`)
All backup scripts operate under `umask 077`:
- Backup directories: Mode `700` (`drwx------`) — accessible only by the root/backup user.
- Backup files: Mode `600` (`-rw-------`) — strictly protected against unprivileged host access.
- Temporary files: Hosted in isolated ephemeral workspaces with automated trap cleanup.

### B. Authenticated Encryption Standard
Backups are encrypted using **GnuPG symmetric encryption with AES-256**:
- **Cipher:** AES-256 (`--cipher-algo AES256`)
- **Key Derivation (S2K):** Iterated and salted with SHA-512 and high iteration count (`--s2k-mode 3 --s2k-digest-algo SHA512 --s2k-count 65011712`).
- **Integrity Protection:** OpenPGP Modification Detection Code (MDC). Tampered ciphertext or incorrect keys fail immediately with a non-zero exit code before any database touch.
- **Process Memory Safety:** Passphrases are piped via file descriptor (`--passphrase-fd 0`), preventing secrets from appearing in process listings (`ps aux`).

### C. Key Management & Disaster Key Recovery
The encryption passphrase (`BACKUP_ENCRYPTION_KEY`) must never be stored inside the Git repository or printed in application logs.

1. **Key Generation:**
   ```bash
   # Generate a 32-byte (256-bit) cryptographically strong passphrase:
   openssl rand -base64 32
   ```
2. **Secure Vaulting:**
   - Store the generated key in an offline, multi-admin password manager or hardware security module (e.g. Bitwarden, 1Password, Vault).
   - In production, populate `BACKUP_ENCRYPTION_KEY` in `.env.production` or maintain an unreadable keyfile `BACKUP_KEY_FILE=/etc/emmaus/backup.key` (mode `400`).
3. **Disaster Recovery Without Environment:**
   If the server host is destroyed, the encrypted `.dump.gpg` archive can be decrypted on any machine with GnuPG and the vaulted passphrase:
   ```bash
   gpg --decrypt --batch --yes backup_file.dump.gpg > restored.dump
   ```

---

## 3. Automated Database Backup Procedure

The script `scripts/backup_db.sh` executes the complete backup lifecycle:

```bash
# Set key in environment or let it read from .env.production / .env
export BACKUP_ENCRYPTION_KEY="<your-vaulted-passphrase>"

# Execute backup
bash scripts/backup_db.sh
```

### Script Execution Steps:
1. **Safety Overwrite Check:** Confirms no existing backup file will be overwritten.
2. **Container Discovery:** Dynamically detects `expert_platform_postgres_prod` (production) or `expert_platform_postgres` (development).
3. **Logical Snapshot:** Executes `pg_dump -U $DB_USER -d $DB_NAME -F c -b` inside the container.
4. **Archive Pre-Validation:** Validates table-of-contents inside the container with `pg_restore --list`. If corrupted, the process aborts immediately.
5. **Authenticated Encryption:** Transfers archive to an isolated host workspace (`mktemp`, mode 700) and encrypts via AES-256 (MDC).
6. **Zero-Plaintext Removal:** Plaintext custom dump is deleted immediately from both container and host.
7. **Permissions & Storage:** Final `.dump.gpg` is saved to `backups/postgres/` with mode `600`.
8. **Retention Management:** Prunes `.dump.gpg` files older than 30 days. Existing legacy dumps are permanently preserved.

**Recommended Production Cron Configuration (Nightly at 02:00 AM UTC):**
```cron
0 2 * * * /bin/bash /home/tsega/projects/expert-question-platform/scripts/backup_db.sh >> /var/log/emmaus-backup.log 2>&1
```

---

## 4. Safe Database Restoration Procedures

The script `scripts/restore_db.sh` is hardened with safety gates to prevent catastrophic data loss.

### A. Core Restoration Rules
1. **Never Targets Live Database by Default:** Restoring into `expert_platform` requires the explicit `--confirm-destructive-restore` flag.
2. **Pre-flight Decryption & Validation:** The archive is decrypted and validated (`pg_restore --list`) **before** any database operation. If corrupted or if the key is wrong, the database is untouched.
3. **Zero Error Suppression:** `pg_restore` errors are never masked with `|| true`. Any error halts the script and reports exact exit status.

### B. Isolated Test Restoration (Recommended First Step)
To verify an archive without stopping services or modifying the live database:

```bash
# Test restore into an ephemeral test database:
bash scripts/restore_db.sh --test-restore

# Or specify a particular backup file:
bash scripts/restore_db.sh --test-restore --file backups/postgres/db_backup_20261116_120000.dump.gpg
```
*What happens:*
- An isolated temporary database (`emmaus_restore_test_<timestamp>`) is created.
- Live database `expert_platform` remains **100% active and untouched**.
- Data and relationships are restored and verified with integrity counts (`questions`, `users`, `audit_logs`).
- Optional `--cleanup-test-db` will automatically drop the test database after verification.

### C. Live Production Restoration (Disaster Recovery)

> [!WARNING]
> This operation will drop and recreate the active database. Ensure all operators are notified.

```bash
# 1. Ensure encryption key is available
export BACKUP_ENCRYPTION_KEY="<your-vaulted-passphrase>"

# 2. Run destructive restore with explicit confirmation flag
bash scripts/restore_db.sh \
  --confirm-destructive-restore \
  --file backups/postgres/db_backup_20261116_120000.dump.gpg

# 3. Verify Alembic migration parity
docker compose exec backend alembic upgrade head
```

---

## 5. Media & Attachments Backup Procedure

To back up uploaded media, attachments, and certificates:

```bash
export BACKUP_ENCRYPTION_KEY="<your-vaulted-passphrase>"
bash scripts/backup_media.sh
```

*What happens:*
- Preserves full file permissions, numeric ownership, and directory timestamps (`tar -cpzf --numeric-owner`).
- Encrypts archive into `backups/media/media_backup_<timestamp>.tar.gz.gpg` (mode `600`).
- If no media files exist, reports cleanly without creating unnecessary archives.

**To Restore Media:**
```bash
gpg --decrypt media_backup_<timestamp>.tar.gz.gpg | tar -xpzf - -C /home/tsega/projects/expert-question-platform/backend
```

---

## 6. Complete Disaster Recovery Playbook (Host Loss)

In the event of total server loss:

1. **Provision Fresh Server:** Ubuntu 22.04+ LTS with Docker Engine and Docker Compose.
2. **Clone Platform Repository:**
   ```bash
   git clone <repo-url> /home/tsega/projects/expert-question-platform
   cd /home/tsega/projects/expert-question-platform
   ```
3. **Restore Environment Secrets:**
   - Retrieve `.env.production` from secure password vault.
   - Verify `BACKUP_ENCRYPTION_KEY`, `SECRET_KEY`, and `POSTGRES_PASSWORD`.
4. **Retrieve Latest Encrypted Backups:**
   - Copy latest `db_backup_<timestamp>.dump.gpg` to `backups/postgres/`.
   - Copy latest `media_backup_<timestamp>.tar.gz.gpg` to `backups/media/`.
5. **Start Infrastructure Services:**
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production up -d postgres redis
   ```
6. **Execute Restore:**
   ```bash
   bash scripts/restore_db.sh --confirm-destructive-restore
   ```
7. **Restore Media Files:**
   ```bash
   gpg --decrypt backups/media/media_backup_latest.tar.gz.gpg | tar -xpzf - -C ./backend
   ```
8. **Start Application Stack:**
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
   ```
9. **Health Verification:**
   ```bash
   bash scripts/health_check.sh
   ```

---

## 7. Historical Recovery Drill & Automated Integrity Suite

To verify historical backup integrity without risking live data or running containers, the platform provides an automated recovery drill:
```bash
bash scripts/tests/historical_restore_drill.sh
```

### A. Execution & Isolation Model
1. **Zero Host/Network Exposure:** Launches an ephemeral PostgreSQL 16 Alpine container with `--network none` and `--tmpfs /var/lib/postgresql/data:rw,noexec,nosuid,size=512m` (runs entirely in RAM; zero host volume attachment).
2. **Guarded Container Ownership:** Assigns a unique run ID label (`emmaus_drill_run_id=emmaus_drill_<timestamp>_<pid>`). The cleanup trap inspects and stops *only* the verified ephemeral container created by that specific invocation, never existing EMMAUS or JUCC containers.
3. **Immutability Baseline Verification:** Before and after drill execution, computes and validates the target backup's SHA-256 (`617814fc...`), file mode (`0600`), size (`64886` bytes), and mtime epoch (`1794478394` for 2026-11-12 13:13:14 EAT). If any parameter differs, the script halts with a critical safety violation.
4. **No Docker Pulls:** Requires `postgres:16-alpine` to exist locally; aborts immediately if absent without initiating external downloads.

### B. Five Automated Database Assertions
Inside the restored database, an automated PL/pgSQL assertion block validates:
1. **Alembic Revision:** Exactly one row in `alembic_version` with version `90369dfabd14`.
2. **Base Table Count:** Exactly 23 public base tables.
3. **Foreign Key Constraint Count:** Exactly 45 foreign key constraints.
4. **Index Classification & Count:** Exactly 105 indexes in total:
   - Primary Key Indexes: 23
   - Unique Constraint Indexes: 2
   - Foreign Key Supporting Indexes: 45
   - Secondary / Application Indexes: 35
5. **Dynamic Foreign Key Orphan Verification:**
   - Queries `pg_constraint` dynamically to check every foreign key in the database exactly once.
   - Respects `confmatchtype`:
     - **MATCH SIMPLE (`'s'`):** Exempts rows where any referencing column is NULL.
     - **MATCH FULL (`'f'`):** Exempts rows where all referencing columns are NULL; raises error if partially NULL.
     - Unsupported types fail closed.
   - Confirms **0 orphaned records** across all 45 foreign keys.

### C. Guarded Cleanup Guarantee
The `EXIT` trap executes on success, failure, or signal interruption (`SIGINT`/`SIGTERM`):
- Verifies container removal via Docker CLI polling.
- Re-verifies historical backup checksum, size, permissions, and mtime.
- Removes scoped temporary directory (`/tmp/emmaus_restore_drill_*`).
- Preserves originating exit codes while reporting cleanup failures.
