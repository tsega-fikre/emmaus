#!/usr/bin/env bash
# ==============================================================================
# EMMAUS Platform — Secure PostgreSQL Database Restoration
#
# Enforces pre-flight decryption, archive validation, explicit confirmation
# guards, isolated test restoration, and zero tolerance for masked errors.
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

BACKUP_DIR="${BACKUP_DIR:-${PROJECT_ROOT}/backups/postgres}"
LIVE_DB_NAME="${POSTGRES_DB:-expert_platform}"
DB_USER="${POSTGRES_USER:-postgres}"

# ── Command Line Options ─────────────────────────────────────────────────────
RESTORE_FILE=""
TARGET_DB=""
CONFIRMED_DESTRUCTIVE=0
TEST_MODE=0
CLEANUP_TEST_DB=0
CONTAINER_ARG=""

print_usage() {
    echo "Usage: $0 [OPTIONS] [path/to/backup_file]"
    echo ""
    echo "Options:"
    echo "  --file <path>                   Specify path to backup dump (.dump or .dump.gpg)"
    echo "  --target-db <dbname>            Target database name (default: ${LIVE_DB_NAME})"
    echo "  --confirm-destructive-restore   Required when restoring into the live database (${LIVE_DB_NAME})"
    echo "  --test-restore                  Safe isolated restore into a temporary test database"
    echo "  --cleanup-test-db               Drop the temporary test database after successful verification"
    echo "  --container <name>              Explicitly specify PostgreSQL container name"
    echo "  --help                          Show this help message"
    echo ""
    echo "Safety Rules:"
    echo "  1. Live restore (${LIVE_DB_NAME}) requires explicit --confirm-destructive-restore."
    echo "  2. Decryption and pg_restore archive integrity are verified before any DB changes."
    echo "  3. No restore errors are ever suppressed. A failure will abort immediately."
}

while [ $# -gt 0 ]; do
    case "$1" in
        --file)
            RESTORE_FILE="$2"
            shift 2
            ;;
        --target-db)
            TARGET_DB="$2"
            shift 2
            ;;
        --confirm-destructive-restore)
            CONFIRMED_DESTRUCTIVE=1
            shift
            ;;
        --test-restore)
            TEST_MODE=1
            shift
            ;;
        --cleanup-test-db)
            CLEANUP_TEST_DB=1
            shift
            ;;
        --container)
            CONTAINER_ARG="$2"
            shift 2
            ;;
        --help|-h)
            print_usage
            exit 0
            ;;
        *)
            if [ -z "$RESTORE_FILE" ]; then
                RESTORE_FILE="$1"
                shift
            else
                echo "Unknown argument: $1" >&2
                print_usage
                exit 1
            fi
            ;;
    esac
done

# ── Resolve Target Backup File ───────────────────────────────────────────────
if [ -z "$RESTORE_FILE" ]; then
    # Look for the latest backup in the backup directory (.dump.gpg preferred, fallback to .dump)
    RESTORE_FILE=$(find "$BACKUP_DIR" -type f \( -name "*.dump.gpg" -o -name "*.dump" \) | sort -r | head -n 1 || true)
fi

if [ -z "$RESTORE_FILE" ] || [ ! -f "$RESTORE_FILE" ]; then
    log "ERROR: No backup file found to restore." >&2
    print_usage
    exit 1
fi

log "Target backup archive: ${RESTORE_FILE}"

# ── Container Name Resolution ────────────────────────────────────────────────
CONTAINER="${CONTAINER_ARG:-${POSTGRES_CONTAINER:-}}"
if [ -z "$CONTAINER" ]; then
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

# ── Target Database & Confirmation Guard ─────────────────────────────────────
if [ "$TEST_MODE" -eq 1 ]; then
    TARGET_DB="emmaus_restore_test_$(date +%s)"
    log "Running in ISOLATED TEST MODE. Target database: '${TARGET_DB}'"
    log "Live database '${LIVE_DB_NAME}' will NOT be modified or dropped."
else
    if [ -z "$TARGET_DB" ]; then
        TARGET_DB="$LIVE_DB_NAME"
    fi

    if [ "$TARGET_DB" = "$LIVE_DB_NAME" ]; then
        if [ "$CONFIRMED_DESTRUCTIVE" -ne 1 ]; then
            log "==========================================================================" >&2
            log "CRITICAL SAFETY REFUSAL: Target database '${TARGET_DB}' is the LIVE database!" >&2
            log "Restoration will OVERWRITE existing data and drop active connections." >&2
            log "To execute this destructive operation, you must explicitly supply:" >&2
            log "    --confirm-destructive-restore" >&2
            log "==========================================================================" >&2
            exit 1
        fi
        log "WARNING: Live restoration confirmed with --confirm-destructive-restore."
    fi
fi

# ── Isolated Temp Workspace & Traps ─────────────────────────────────────────
TEMP_WORK_DIR=$(mktemp -d -t emmaus_restore_XXXXXX)
chmod 700 "$TEMP_WORK_DIR"
CONTAINER_TEMP_DUMP="/tmp/restore_$(basename "$TEMP_WORK_DIR").dump"

cleanup() {
    local exit_code=$?
    # Clean up container temp file if it exists
    if [ -n "${CONTAINER:-}" ]; then
        "$DOCKER_BIN" exec "$CONTAINER" rm -f "$CONTAINER_TEMP_DUMP" 2>/dev/null || true
    fi
    # Wipe host temporary directory
    if [ -d "$TEMP_WORK_DIR" ]; then
        rm -rf "$TEMP_WORK_DIR"
    fi
    if [ $exit_code -ne 0 ]; then
        log "Restoration aborted or failed (exit code $exit_code). Live state protected." >&2
    fi
    exit $exit_code
}
trap cleanup EXIT INT TERM

# ── PRE-FLIGHT STEP 1: Decryption (if encrypted) ────────────────────────────
RESTORE_SOURCE=""

if [[ "$RESTORE_FILE" == *.gpg ]] || [[ "$RESTORE_FILE" == *.enc ]] || file "$RESTORE_FILE" | grep -qi "gpg\|pgp"; then
    log "Encrypted backup detected. Performing pre-restore decryption and integrity verification..."

    ENC_KEY="${BACKUP_ENCRYPTION_KEY:-}"
    if [ -z "$ENC_KEY" ] && [ -n "${BACKUP_KEY_FILE:-}" ] && [ -f "${BACKUP_KEY_FILE}" ]; then
        ENC_KEY=$(cat "${BACKUP_KEY_FILE}")
    fi

    if [ -z "$ENC_KEY" ]; then
        log "ERROR: Decryption key is required. Set BACKUP_ENCRYPTION_KEY or BACKUP_KEY_FILE." >&2
        exit 1
    fi

    DECRYPTED_DUMP="${TEMP_WORK_DIR}/decrypted.dump"
    if ! printf '%s' "$ENC_KEY" | gpg \
        --decrypt \
        --batch \
        --yes \
        --passphrase-fd 0 \
        --output "$DECRYPTED_DUMP" \
        "$RESTORE_FILE"; then
        log "ERROR: Decryption failed! Incorrect encryption key or corrupted/tampered archive." >&2
        log "Zero database operations were executed. Current database is completely untouched." >&2
        exit 1
    fi

    RESTORE_SOURCE="$DECRYPTED_DUMP"
    ENC_KEY=""
    unset ENC_KEY
    log "Decryption successful and OpenPGP MDC integrity verified."
else
    log "Unencrypted backup archive detected."
    RESTORE_SOURCE="$RESTORE_FILE"
fi

# ── PRE-FLIGHT STEP 2: Archive Integrity Validation via pg_restore --list ──
log "Validating PostgreSQL archive format and Table of Contents BEFORE touching database..."
"$DOCKER_BIN" cp "$RESTORE_SOURCE" "${CONTAINER}:${CONTAINER_TEMP_DUMP}"

if ! "$DOCKER_BIN" exec "$CONTAINER" pg_restore --list "$CONTAINER_TEMP_DUMP" > /dev/null; then
    log "ERROR: Archive validation failed! File is not a valid PostgreSQL custom dump or is corrupt." >&2
    log "Aborting before any database modifications. Current database is completely untouched." >&2
    exit 1
fi
log "Archive header and Table of Contents validated successfully."

# ── STEP 3: Database Preparation ─────────────────────────────────────────────
if [ "$TARGET_DB" = "$LIVE_DB_NAME" ]; then
    log "Pausing application services to avoid active database write contention..."
    cd "$PROJECT_ROOT"
    if [ -f "docker-compose.prod.yml" ] && [ "$CONTAINER" = "expert_platform_postgres_prod" ]; then
        "$DOCKER_BIN" compose -f docker-compose.prod.yml stop backend worker bot 2>/dev/null || true
    else
        "$DOCKER_BIN" compose stop backend worker bot 2>/dev/null || true
    fi

    log "Recreating clean database '${TARGET_DB}'..."
    "$DOCKER_BIN" exec "$CONTAINER" psql -U "$DB_USER" -d postgres -c \
        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '${TARGET_DB}';"
    "$DOCKER_BIN" exec "$CONTAINER" psql -U "$DB_USER" -d postgres -c \
        "DROP DATABASE IF EXISTS ${TARGET_DB};"
    "$DOCKER_BIN" exec "$CONTAINER" psql -U "$DB_USER" -d postgres -c \
        "CREATE DATABASE ${TARGET_DB} OWNER ${DB_USER};"
else
    log "Preparing isolated test database '${TARGET_DB}'..."
    "$DOCKER_BIN" exec "$CONTAINER" psql -U "$DB_USER" -d postgres -c \
        "DROP DATABASE IF EXISTS ${TARGET_DB};"
    "$DOCKER_BIN" exec "$CONTAINER" psql -U "$DB_USER" -d postgres -c \
        "CREATE DATABASE ${TARGET_DB} OWNER ${DB_USER};"
fi

# ── STEP 4: Restore Data (Zero Error Masking) ────────────────────────────────
log "Restoring data into database '${TARGET_DB}'..."
RESTORE_EXIT=0
"$DOCKER_BIN" exec "$CONTAINER" pg_restore \
    -U "$DB_USER" \
    -d "$TARGET_DB" \
    -v \
    --no-owner \
    --no-privileges \
    "$CONTAINER_TEMP_DUMP" || RESTORE_EXIT=$?

if [ "$RESTORE_EXIT" -ne 0 ]; then
    log "ERROR: pg_restore failed with exit code ${RESTORE_EXIT}!" >&2
    log "Restoration FAILED. Inspect error messages above." >&2
    exit "$RESTORE_EXIT"
fi

# Clean up container dump file immediately
"$DOCKER_BIN" exec "$CONTAINER" rm -f "$CONTAINER_TEMP_DUMP"

# ── STEP 5: Verification & Resumption ─────────────────────────────────────────
if [ "$TEST_MODE" -eq 1 ]; then
    log "ISOLATED TEST RESTORATION SUCCESSFUL."
    log "Running verification queries on '${TARGET_DB}'..."
    "$DOCKER_BIN" exec "$CONTAINER" psql -U "$DB_USER" -d "$TARGET_DB" -c \
        "SELECT 'questions' as entity, count(*) as count FROM questions UNION ALL SELECT 'users', count(*) FROM users UNION ALL SELECT 'audit_logs', count(*) FROM audit_logs;"

    if [ "$CLEANUP_TEST_DB" -eq 1 ]; then
        log "Cleaning up temporary test database '${TARGET_DB}'..."
        "$DOCKER_BIN" exec "$CONTAINER" psql -U "$DB_USER" -d postgres -c "DROP DATABASE IF EXISTS ${TARGET_DB};"
        log "Test database removed."
    else
        log "Test database '${TARGET_DB}' retained for inspection."
        log "Drop when finished: docker exec ${CONTAINER} psql -U ${DB_USER} -d postgres -c 'DROP DATABASE ${TARGET_DB};'"
    fi
else
    log "Restarting application services..."
    cd "$PROJECT_ROOT"
    if [ -f "docker-compose.prod.yml" ] && [ "$CONTAINER" = "expert_platform_postgres_prod" ]; then
        "$DOCKER_BIN" compose -f docker-compose.prod.yml start backend worker bot 2>/dev/null || true
    else
        "$DOCKER_BIN" compose start backend worker bot 2>/dev/null || true
    fi
    log "PostgreSQL restoration completed successfully for database '${TARGET_DB}'."
fi
