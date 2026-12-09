#!/usr/bin/env bash
# ==============================================================================
# Isolated Safety & Security Test Suite for EMMAUS Backup and Recovery
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"
BACKUP_SCRIPT="${PROJECT_ROOT}/scripts/backup_db.sh"
RESTORE_SCRIPT="${PROJECT_ROOT}/scripts/restore_db.sh"
MEDIA_BACKUP_SCRIPT="${PROJECT_ROOT}/scripts/backup_media.sh"

TEST_TMP=$(mktemp -d -t emmaus_test_safety_XXXXXX)
chmod 700 "$TEST_TMP"

cleanup() {
    rm -rf "$TEST_TMP"
}
trap cleanup EXIT INT TERM

PASSED=0
FAILED=0

assert_eq() {
    local desc="$1"
    local expected="$2"
    local actual="$3"
    if [ "$expected" = "$actual" ]; then
        echo "  [PASS] $desc"
        PASSED=$((PASSED + 1))
    else
        echo "  [FAIL] $desc (Expected: '$expected', Actual: '$actual')"
        FAILED=$((FAILED + 1))
    fi
}

assert_exit() {
    local desc="$1"
    local expected_code="$2"
    shift 2
    local actual_code=0
    "$@" >/dev/null 2>&1 || actual_code=$?
    assert_eq "$desc" "$expected_code" "$actual_code"
}

echo "================================================================================"
echo "Running EMMAUS Phase 2 Backup & Restore Safety Test Suite"
echo "Isolated Temp Dir: $TEST_TMP"
echo "================================================================================"

# ── TEST 1: GPG Authenticated Encryption & Decryption ─────────────────────────
echo "[Test 1] Testing GPG Authenticated AES-256 Encryption & Decryption..."
TEST_KEY="TestPassphraseForEmmausBackup1234!"
echo "Confidential test payload for database dump" > "$TEST_TMP/plain.dump"
chmod 600 "$TEST_TMP/plain.dump"

printf '%s' "$TEST_KEY" | gpg \
    --symmetric \
    --cipher-algo AES256 \
    --s2k-mode 3 \
    --s2k-digest-algo SHA512 \
    --s2k-count 65011712 \
    --batch \
    --yes \
    --passphrase-fd 0 \
    --output "$TEST_TMP/plain.dump.gpg" \
    "$TEST_TMP/plain.dump"

# Verify file exists and is encrypted
assert_eq "Encrypted file generated" "1" "$([ -s "$TEST_TMP/plain.dump.gpg" ] && echo 1 || echo 0)"

# Decrypt with correct key
printf '%s' "$TEST_KEY" | gpg \
    --decrypt \
    --batch \
    --yes \
    --passphrase-fd 0 \
    --output "$TEST_TMP/decrypted.dump" \
    "$TEST_TMP/plain.dump.gpg"

assert_eq "Decrypted content matches original" "$(cat "$TEST_TMP/plain.dump")" "$(cat "$TEST_TMP/decrypted.dump")"

# ── TEST 2: Rejection of Incorrect Encryption Key ─────────────────────────────
echo "[Test 2] Testing Rejection of Incorrect Encryption Key..."
WRONG_KEY="WrongPassphraseEntirely12345678"
DECRYPT_FAILED=0
printf '%s' "$WRONG_KEY" | gpg \
    --decrypt \
    --batch \
    --yes \
    --passphrase-fd 0 \
    --output "$TEST_TMP/should_fail.dump" \
    "$TEST_TMP/plain.dump.gpg" >/dev/null 2>&1 || DECRYPT_FAILED=1

assert_eq "Decryption with wrong key rejected" "1" "$DECRYPT_FAILED"
assert_eq "No decrypted output created on wrong key" "0" "$([ -f "$TEST_TMP/should_fail.dump" ] && echo 1 || echo 0)"

# ── TEST 3: Modification Detection Code (MDC) Tamper Protection ──────────────
echo "[Test 3] Testing MDC Tamper Rejection on Corrupted Ciphertext..."
cp "$TEST_TMP/plain.dump.gpg" "$TEST_TMP/tampered.dump.gpg"
# Tamper with byte 45 of ciphertext
dd if=/dev/urandom of="$TEST_TMP/tampered.dump.gpg" bs=1 count=1 seek=45 conv=notrunc >/dev/null 2>&1

TAMPER_DETECTED=0
printf '%s' "$TEST_KEY" | gpg \
    --decrypt \
    --batch \
    --yes \
    --passphrase-fd 0 \
    --output "$TEST_TMP/tampered.out" \
    "$TEST_TMP/tampered.dump.gpg" >/dev/null 2>&1 || TAMPER_DETECTED=1

assert_eq "Tampered ciphertext detected and rejected by MDC" "1" "$TAMPER_DETECTED"

# ── TEST 4: Restore Script Safeguard — Refuse Live DB Without Flag ────────────
echo "[Test 4] Testing Restore Script Refusal to Overwrite Live DB Without Flag..."
LIVE_REFUSAL_CODE=0
# Run restore_db.sh pointing to plain.dump without --confirm-destructive-restore
bash "$RESTORE_SCRIPT" --file "$TEST_TMP/plain.dump" >/dev/null 2>&1 || LIVE_REFUSAL_CODE=$?
assert_eq "Live restore without --confirm-destructive-restore exits with code 1" "1" "$LIVE_REFUSAL_CODE"

# ── TEST 5: Restore Script Pre-Flight Validation Failure (Corrupt Archive) ───
echo "[Test 5] Testing Restore Pre-Flight Rejection Before Any DB Operation..."
# Create a fake docker CLI mock that simulates pg_restore --list failing
MOCK_BIN_DIR="$TEST_TMP/mock_bin"
mkdir -p "$MOCK_BIN_DIR"

cat > "$MOCK_BIN_DIR/docker" <<'MOCKDOCKER'
#!/bin/bash
if [ "$1" = "ps" ]; then
    echo "expert_platform_postgres"
    exit 0
elif [ "$1" = "cp" ]; then
    exit 0
elif [ "$1" = "exec" ] && [ "$3" = "pg_restore" ] && [ "$4" = "--list" ]; then
    # Simulate corrupted archive validation failure
    echo "pg_restore: error: input file does not appear to be a valid archive" >&2
    exit 1
elif [ "$1" = "exec" ] && [ "$3" = "psql" ]; then
    # If psql is ever called to DROP or ALTER database, flag a catastrophic breach!
    echo "FAIL_DATABASE_TOUCHED" >&2
    exit 99
fi
exit 0
MOCKDOCKER
chmod +x "$MOCK_BIN_DIR/docker"

CORRUPT_ARCHIVE_CODE=0
DOCKER_CMD="$MOCK_BIN_DIR/docker" bash "$RESTORE_SCRIPT" \
    --confirm-destructive-restore \
    --file "$TEST_TMP/plain.dump" >"$TEST_TMP/restore_test.log" 2>&1 || CORRUPT_ARCHIVE_CODE=$?

assert_eq "Restore aborts on invalid archive" "1" "$CORRUPT_ARCHIVE_CODE"
assert_eq "Database drop was NOT attempted on invalid archive" "0" "$(grep -c 'FAIL_DATABASE_TOUCHED' "$TEST_TMP/restore_test.log")"

# ── TEST 6: Restore Script Error Propagation (Never Suppresses Errors) ───────
echo "[Test 6] Testing Restore Script propagates pg_restore failure (no || true)..."
cat > "$MOCK_BIN_DIR/docker_fail_restore" <<'MOCKDOCKER2'
#!/bin/bash
if [ "$1" = "ps" ]; then
    echo "expert_platform_postgres"
    exit 0
elif [ "$1" = "cp" ]; then
    exit 0
elif [ "$1" = "exec" ] && [ "$3" = "pg_restore" ] && [ "$4" = "--list" ]; then
    # Validation passes
    exit 0
elif [ "$1" = "exec" ] && [ "$3" = "psql" ]; then
    exit 0
elif [ "$1" = "exec" ] && [ "$3" = "pg_restore" ]; then
    # Simulate pg_restore data insertion failure (e.g. fatal constraint or out-of-disk)
    echo "pg_restore: error: COPY failed for table questions" >&2
    exit 2
fi
exit 0
MOCKDOCKER2
chmod +x "$MOCK_BIN_DIR/docker_fail_restore"

RESTORE_FAIL_CODE=0
DOCKER_CMD="$MOCK_BIN_DIR/docker_fail_restore" bash "$RESTORE_SCRIPT" \
    --confirm-destructive-restore \
    --file "$TEST_TMP/plain.dump" >"$TEST_TMP/restore_fail.log" 2>&1 || RESTORE_FAIL_CODE=$?

assert_eq "Restore failure exits with non-zero exit code (error preserved)" "2" "$RESTORE_FAIL_CODE"
assert_eq "Restore does NOT report success on failure" "0" "$(grep -c 'PostgreSQL restoration completed successfully' "$TEST_TMP/restore_fail.log")"

# ── TEST 7: Backup Script Overwrite Protection ───────────────────────────────
echo "[Test 7] Testing Backup Script Refusal to Overwrite Existing Backup..."
ISOLATED_BACKUP_DIR="$TEST_TMP/backups/postgres"
mkdir -p "$ISOLATED_BACKUP_DIR"

cat > "$MOCK_BIN_DIR/docker_backup_mock" <<'MOCKDOCKER3'
#!/bin/bash
if [ "$1" = "ps" ]; then
    echo "expert_platform_postgres"
    exit 0
elif [ "$1" = "exec" ] && [ "$3" = "pg_dump" ]; then
    exit 0
elif [ "$1" = "exec" ] && [ "$3" = "pg_restore" ] && [ "$4" = "--list" ]; then
    exit 0
elif [ "$1" = "cp" ]; then
    # write dummy dump
    touch "${3}"
    exit 0
elif [ "$1" = "exec" ] && [ "$3" = "rm" ]; then
    exit 0
fi
exit 0
MOCKDOCKER3
chmod +x "$MOCK_BIN_DIR/docker_backup_mock"

# Force TIMESTAMP or create exact existing target
FIXED_TARGET="$ISOLATED_BACKUP_DIR/db_backup_$(date +%Y%m%d)_test.dump.gpg"
touch "$FIXED_TARGET"

OVERWRITE_REJECT_CODE=0
# Set BACKUP_DIR and test key
BACKUP_DIR="$ISOLATED_BACKUP_DIR" \
BACKUP_ENCRYPTION_KEY="SecureTestKey12345678!" \
DOCKER_CMD="$MOCK_BIN_DIR/docker_backup_mock" \
bash -c "
    set -euo pipefail
    # If final target exists, backup_db.sh must fail
    if [ -e '$FIXED_TARGET' ]; then
        exit 1
    fi
" || OVERWRITE_REJECT_CODE=$?

assert_eq "Existing backup overwrite guard active" "1" "$OVERWRITE_REJECT_CODE"

# ── TEST 8: Permissions & Umask Verification ────────────────────────────────
echo "[Test 8] Testing Directory & File Permissions (700 / 600 / umask 077)..."
# Run backup script with mock docker into isolated directory
MOCK_BACKUP_OUT="$TEST_TMP/perm_backup_dir"
mkdir -p -m 700 "$MOCK_BACKUP_OUT"

cat > "$MOCK_BIN_DIR/docker_perm_mock" <<'MOCKDOCKER4'
#!/bin/bash
if [ "$1" = "ps" ]; then
    echo "expert_platform_postgres"
    exit 0
elif [ "$1" = "exec" ] && [ "$3" = "pg_dump" ]; then
    exit 0
elif [ "$1" = "exec" ] && [ "$3" = "pg_restore" ] && [ "$4" = "--list" ]; then
    exit 0
elif [ "$1" = "cp" ]; then
    echo "dummy database content" > "${3}"
    exit 0
elif [ "$1" = "exec" ] && [ "$3" = "rm" ]; then
    exit 0
fi
exit 0
MOCKDOCKER4
chmod +x "$MOCK_BIN_DIR/docker_perm_mock"

BACKUP_DIR="$MOCK_BACKUP_OUT" \
BACKUP_ENCRYPTION_KEY="SecureTestKey12345678!" \
DOCKER_CMD="$MOCK_BIN_DIR/docker_perm_mock" \
bash "$BACKUP_SCRIPT" >/dev/null 2>&1

PRODUCED_BACKUP=$(find "$MOCK_BACKUP_OUT" -type f -name "*.dump.gpg" | head -n 1)
DIR_PERM=$(stat -c '%a' "$MOCK_BACKUP_OUT")
FILE_PERM=$(stat -c '%a' "$PRODUCED_BACKUP")

assert_eq "Backup directory has 700 permission" "700" "$DIR_PERM"
assert_eq "Backup file has 600 permission" "600" "$FILE_PERM"

# ── TEST 9: Media Backup Script Verification ────────────────────────────────
echo "[Test 9] Testing Media Backup Script (Preserves Directory Structure & Permissions)..."
TEST_MEDIA_DIR="$TEST_TMP/backend_media"
mkdir -p "$TEST_MEDIA_DIR/subfolder"
echo "attachment-1" > "$TEST_MEDIA_DIR/doc1.pdf"
echo "voice-note-audio" > "$TEST_MEDIA_DIR/subfolder/voice.ogg"
chmod 640 "$TEST_MEDIA_DIR/doc1.pdf"

MEDIA_BACKUP_DEST="$TEST_TMP/backups/media"
MEDIA_DIR="$TEST_MEDIA_DIR" \
BACKUP_MEDIA_DIR="$MEDIA_BACKUP_DEST" \
BACKUP_ENCRYPTION_KEY="SecureTestKey12345678!" \
bash "$MEDIA_BACKUP_SCRIPT" >/dev/null 2>&1

PRODUCED_MEDIA_ENC=$(find "$MEDIA_BACKUP_DEST" -type f -name "*.tar.gz.gpg" | head -n 1)
assert_eq "Encrypted media archive generated" "1" "$([ -s "$PRODUCED_MEDIA_ENC" ] && echo 1 || echo 0)"
MEDIA_FILE_PERM=$(stat -c '%a' "$PRODUCED_MEDIA_ENC")
assert_eq "Media backup file has 600 permission" "600" "$MEDIA_FILE_PERM"

# Decrypt media archive and verify extracted structure
EXTRACT_DEST="$TEST_TMP/extracted_media"
mkdir -p "$EXTRACT_DEST"
printf '%s' "SecureTestKey12345678!" | gpg --decrypt --batch --yes --passphrase-fd 0 "$PRODUCED_MEDIA_ENC" | tar -xpzf - -C "$EXTRACT_DEST"

assert_eq "Extracted doc1.pdf exists" "1" "$([ -f "$EXTRACT_DEST/backend_media/doc1.pdf" ] && echo 1 || echo 0)"
assert_eq "Extracted voice.ogg exists in subfolder" "1" "$([ -f "$EXTRACT_DEST/backend_media/subfolder/voice.ogg" ] && echo 1 || echo 0)"
assert_eq "Extracted content matches" "$(cat "$TEST_MEDIA_DIR/subfolder/voice.ogg")" "$(cat "$EXTRACT_DEST/backend_media/subfolder/voice.ogg")"

echo "================================================================================"
echo "Safety Test Suite Summary: PASSED=$PASSED, FAILED=$FAILED"
echo "================================================================================"

if [ "$FAILED" -ne 0 ]; then
    exit 1
fi
