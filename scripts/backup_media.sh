#!/usr/bin/env bash
# ==============================================================================
# EMMAUS Platform — Secure Media & Attachments Backup
#
# Archives and encrypts user attachments, audio files, and documents while
# preserving permissions, timestamps, and directory structure.
# ==============================================================================
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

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

MEDIA_SRC_DIR="${MEDIA_DIR:-${PROJECT_ROOT}/backend/media}"
BACKUP_DIR="${BACKUP_MEDIA_DIR:-${PROJECT_ROOT}/backups/media}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
RAW_ARCHIVE_NAME="media_backup_${TIMESTAMP}.tar.gz"
ENC_FILENAME="${RAW_ARCHIVE_NAME}.gpg"
FINAL_TARGET="${BACKUP_DIR}/${ENC_FILENAME}"

mkdir -p -m 700 "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

if [ -e "$FINAL_TARGET" ]; then
    log "ERROR: Target backup file already exists: ${FINAL_TARGET}" >&2
    exit 1
fi

if [ ! -d "$MEDIA_SRC_DIR" ]; then
    log "NOTICE: Media directory '${MEDIA_SRC_DIR}' does not exist yet. No media files to back up."
    exit 0
fi

FILE_COUNT=$(find "$MEDIA_SRC_DIR" -type f | wc -l)
if [ "$FILE_COUNT" -eq 0 ]; then
    log "NOTICE: Media directory '${MEDIA_SRC_DIR}' is empty (0 files). Skipping archive creation."
    exit 0
fi

# ── Encryption Key Verification ──────────────────────────────────────────────
ENC_KEY="${BACKUP_ENCRYPTION_KEY:-}"
if [ -z "$ENC_KEY" ] && [ -n "${BACKUP_KEY_FILE:-}" ] && [ -f "${BACKUP_KEY_FILE}" ]; then
    ENC_KEY=$(cat "${BACKUP_KEY_FILE}")
fi

if [ -z "$ENC_KEY" ]; then
    log "ERROR: Encryption key is required. BACKUP_ENCRYPTION_KEY or BACKUP_KEY_FILE is not set." >&2
    exit 1
fi

# ── Isolated Temp Workspace & Traps ─────────────────────────────────────────
TEMP_WORK_DIR=$(mktemp -d -t emmaus_media_backup_XXXXXX)
chmod 700 "$TEMP_WORK_DIR"

cleanup() {
    local exit_code=$?
    if [ -d "$TEMP_WORK_DIR" ]; then
        rm -rf "$TEMP_WORK_DIR"
    fi
    ENC_KEY=""
    unset ENC_KEY
    if [ $exit_code -ne 0 ]; then
        log "Media backup aborted or failed (exit code $exit_code)." >&2
    fi
    exit $exit_code
}
trap cleanup EXIT INT TERM

log "Starting encrypted backup for ${FILE_COUNT} media file(s) from '${MEDIA_SRC_DIR}'..."

# 1. Create tar archive preserving permissions, ownership, and timestamps
tar -cpzf "${TEMP_WORK_DIR}/${RAW_ARCHIVE_NAME}" \
    --numeric-owner \
    -C "$(dirname "$MEDIA_SRC_DIR")" \
    "$(basename "$MEDIA_SRC_DIR")"

# 2. Encrypt using authenticated GPG AES-256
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
    "${TEMP_WORK_DIR}/${RAW_ARCHIVE_NAME}"

rm -f "${TEMP_WORK_DIR}/${RAW_ARCHIVE_NAME}"

if [ ! -s "${TEMP_WORK_DIR}/${ENC_FILENAME}" ]; then
    log "ERROR: Encrypted media archive is empty." >&2
    exit 1
fi

chmod 600 "${TEMP_WORK_DIR}/${ENC_FILENAME}"
mv -n "${TEMP_WORK_DIR}/${ENC_FILENAME}" "$FINAL_TARGET"

ARCHIVE_SIZE=$(du -h "$FINAL_TARGET" | cut -f1)
log "Encrypted media backup created: ${FINAL_TARGET} (${ARCHIVE_SIZE}, permissions: 600)"

# Prune old media backups
DELETED=$(find "$BACKUP_DIR" -type f -name "media_backup_*.tar.gz.gpg" -mtime +"$RETENTION_DAYS" -delete -print | wc -l)
if [ "$DELETED" -gt 0 ]; then
    log "Pruned $DELETED media backup(s) older than $RETENTION_DAYS days."
fi

log "Media backup completed successfully."
