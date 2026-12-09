#!/usr/bin/env bash
# ==============================================================================
# EMMAUS Platform — Secure Automated PostgreSQL Backup
#
# Creates encrypted, permission-restricted backups with archive validation,
# safe trap cleanup, and non-destructive overwrite guards.
# ==============================================================================
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
DOCKER_BIN="${DOCKER_CMD:-docker}"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"
}

# ── Load environment if present ──────────────────────────────────────────────
ENV_FILE="${ENV_FILE:-}"
if [ -z "$ENV_FILE" ]; then
    if [ -f "${PROJECT_ROOT}/.env.production" ]; then
        ENV_FILE="${PROJECT_ROOT}/.env.production"
    elif [ -f "${PROJECT_ROOT}/.env" ]; then
        ENV_FILE="${PROJECT_ROOT}/.env"
    fi
fi

if [ -n "$ENV_FILE" ] && [ -f "$ENV_FILE" ]; then
    set -a
    # shellcheck disable=SC1090
    source "$ENV_FILE"
    set +a
fi

# ── Configuration & Overrides ────────────────────────────────────────────────
BACKUP_DIR="${BACKUP_DIR:-${PROJECT_ROOT}/backups/postgres}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
DB_USER="${POSTGRES_USER:-postgres}"
DB_NAME="${POSTGRES_DB:-expert_platform}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
RAW_DUMP_NAME="db_backup_${TIMESTAMP}.dump"
ENC_FILENAME="${RAW_DUMP_NAME}.gpg"
FINAL_TARGET="${BACKUP_DIR}/${ENC_FILENAME}"

# ── Safe Directory & Overwrite Checks ────────────────────────────────────────
mkdir -p -m 700 "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

if [ -e "$FINAL_TARGET" ]; then
    log "ERROR: Target backup file already exists: ${FINAL_TARGET}" >&2
    log "Overwriting existing backup files is strictly prohibited." >&2
    exit 1
fi

# ── Container Name Resolution ────────────────────────────────────────────────
CONTAINER="${POSTGRES_CONTAINER:-}"
if [ -z "$CONTAINER" ]; then
    # Dynamically discover running PostgreSQL container
    if "$DOCKER_BIN" ps --format '{{.Names}}' 2>/dev/null | grep -q '^expert_platform_postgres_prod$'; then
        CONTAINER="expert_platform_postgres_prod"
    elif "$DOCKER_BIN" ps --format '{{.Names}}' 2>/dev/null | grep -q '^expert_platform_postgres$'; then
        CONTAINER="expert_platform_postgres"
    elif "$DOCKER_BIN" ps -a --format '{{.Names}}' 2>/dev/null | grep -q '^expert_platform_postgres_prod$'; then
        CONTAINER="expert_platform_postgres_prod"
    else
        CONTAINER="expert_platform_postgres"
    fi
fi

# ── Encryption Key Verification ──────────────────────────────────────────────
# Key may be passed via BACKUP_ENCRYPTION_KEY or BACKUP_KEY_FILE
ENC_KEY="${BACKUP_ENCRYPTION_KEY:-}"
if [ -z "$ENC_KEY" ] && [ -n "${BACKUP_KEY_FILE:-}" ] && [ -f "${BACKUP_KEY_FILE}" ]; then
    ENC_KEY=$(cat "${BACKUP_KEY_FILE}")
fi

if [ -z "$ENC_KEY" ]; then
    log "ERROR: Encryption key is required. BACKUP_ENCRYPTION_KEY or BACKUP_KEY_FILE is not set." >&2
    log "Plaintext backups are prohibited for privacy and safety." >&2
    log "Set BACKUP_ENCRYPTION_KEY in your environment or provide BACKUP_KEY_FILE." >&2
    exit 1
fi

if [ ${#ENC_KEY} -lt 16 ]; then
    log "ERROR: BACKUP_ENCRYPTION_KEY must be at least 16 characters long." >&2
    exit 1
fi

# ── Isolated Host Temp Workspace & Traps ─────────────────────────────────────
TEMP_WORK_DIR=$(mktemp -d -t emmaus_backup_XXXXXX)
chmod 700 "$TEMP_WORK_DIR"

cleanup() {
    local exit_code=$?
    # Remove container temp dump if present
    if [ -n "${CONTAINER:-}" ]; then
        "$DOCKER_BIN" exec "$CONTAINER" rm -f "/tmp/${RAW_DUMP_NAME}" 2>/dev/null || true
    fi
    # Wipe host temporary working directory
    if [ -d "$TEMP_WORK_DIR" ]; then
        rm -rf "$TEMP_WORK_DIR"
    fi
    # Clear key variable from memory
    ENC_KEY=""
    unset ENC_KEY
    if [ $exit_code -ne 0 ]; then
        log "Backup process aborted or failed (exit code $exit_code). Temporary files cleaned up." >&2
    fi
    exit $exit_code
}
trap cleanup EXIT INT TERM

log "Starting encrypted PostgreSQL backup for database '${DB_NAME}' using container '${CONTAINER}'..."

# ── 1. Execute logical dump inside container ─────────────────────────────────
log "Creating database dump inside container..."
"$DOCKER_BIN" exec "$CONTAINER" pg_dump \
    -U "$DB_USER" \
    -d "$DB_NAME" \
    -F c \
    -b \
    -f "/tmp/${RAW_DUMP_NAME}"

# ── 2. Verify archive integrity BEFORE extracting ────────────────────────────
log "Verifying dump integrity inside container with pg_restore --list..."
if ! "$DOCKER_BIN" exec "$CONTAINER" pg_restore --list "/tmp/${RAW_DUMP_NAME}" > /dev/null; then
    log "ERROR: pg_restore verification failed! Dump is corrupt or incomplete." >&2
    exit 1
fi
log "Archive table of contents verified successfully."

# ── 3. Copy dump to host temporary workspace ─────────────────────────────────
log "Copying verified dump to isolated host workspace..."
"$DOCKER_BIN" cp "${CONTAINER}:/tmp/${RAW_DUMP_NAME}" "${TEMP_WORK_DIR}/${RAW_DUMP_NAME}"
chmod 600 "${TEMP_WORK_DIR}/${RAW_DUMP_NAME}"
"$DOCKER_BIN" exec "$CONTAINER" rm -f "/tmp/${RAW_DUMP_NAME}"

# ── 4. Authenticated Encryption via GnuPG (AES-256 with MDC) ─────────────────
log "Encrypting backup with authenticated AES-256 (GPG S2K SHA-512, MDC integrity protection)..."
printf '%s' "$ENC_KEY" | gpg \
    --symmetric \
    --cipher-algo AES256 \
    --s2k-mode 3 \
    --s2k-digest-algo SHA512 \
    --s2k-count 65011712 \
    --batch \
    --yes \
    --passphrase-fd 0 \
    --output "${TEMP_WORK_DIR}/${ENC_FILENAME}" \
    "${TEMP_WORK_DIR}/${RAW_DUMP_NAME}"

# Immediately remove plaintext dump from host
rm -f "${TEMP_WORK_DIR}/${RAW_DUMP_NAME}"

# ── 5. Verify encrypted output file exists and is non-empty ──────────────────
if [ ! -s "${TEMP_WORK_DIR}/${ENC_FILENAME}" ]; then
    log "ERROR: Encrypted backup file is empty or missing." >&2
    exit 1
fi

chmod 600 "${TEMP_WORK_DIR}/${ENC_FILENAME}"
mv -n "${TEMP_WORK_DIR}/${ENC_FILENAME}" "$FINAL_TARGET"

FILE_SIZE=$(du -h "$FINAL_TARGET" | cut -f1)
log "Encrypted backup successfully created: ${FINAL_TARGET} (${FILE_SIZE}, permissions: 600)"

# ── 6. Prune backups older than retention period ─────────────────────────────
# IMPORTANT: Prunes ONLY newly formatted .dump.gpg files. Never deletes legacy .dump files.
DELETED=$(find "$BACKUP_DIR" -type f -name "db_backup_*.dump.gpg" -mtime +"$RETENTION_DAYS" -delete -print | wc -l)
if [ "$DELETED" -gt 0 ]; then
    log "Pruned $DELETED encrypted backup(s) older than $RETENTION_DAYS days."
fi

log "PostgreSQL backup completed successfully."
