#!/usr/bin/env bash
set -euo pipefail
umask 077

CONTAINER_NAME="emmaus_historical_verify_pg_20261116"
TARGET_BACKUP="/home/tsega/projects/expert-question-platform/backups/postgres/db_backup_20261112_131314.dump"

# Established Known Historical Baseline Values
KNOWN_SHA256="617814fcd0e294f019da13cb4fed149989897fb94ab4349ede04a589394aa978"
KNOWN_SIZE="64886"
KNOWN_PERMS="600"
KNOWN_MTIME="1794478394" # 2026-11-12 13:13:14 EAT

# Unique ownership label for this specific run
RUN_ID="emmaus_drill_$(date +%s)_$$"
CONTAINER_LABEL_KEY="emmaus_drill_run_id"

# Initialize state variables
CREATED_BY_THIS_RUN=0
INTERRUPTED=0
BASELINE_COMPLETE=0
DRILL_EXECUTION_SUCCESS=0
DRILL_TEMP_DIR=""

# ── 1. Docker Status Verification Helper ──
# Returns:
#   0 -> Container exists
#   1 -> Container confirmed absent (Docker command succeeded)
#   2 -> Docker daemon/CLI error
check_container_exists() {
  local cname="$1"
  local ps_output
  if ! ps_output=$(docker ps -a --format '{{.Names}}' 2>&1); then
    echo "DOCKER ERROR: Failed to execute docker ps: ${ps_output}" >&2
    return 2
  fi
  if echo "${ps_output}" | grep -q "^${cname}$"; then
    return 0
  else
    return 1
  fi
}

# ── 2. Signal & Interrupt Handlers ──
handle_interrupt() {
  local sig=$1
  echo "Signal SIG${sig} received. Drill interrupted by operator!" >&2
  INTERRUPTED=1
  exit 130
}
trap 'handle_interrupt INT' INT
trap 'handle_interrupt TERM' TERM

# ── 3. Guarded Failure-Safe Cleanup Trap ──
cleanup() {
  local exit_code=$?
  if [ "${INTERRUPTED:-0}" -eq 1 ] && [ "$exit_code" -eq 0 ]; then
    exit_code=130
  fi
  echo "Executing guarded cleanup trap (originating exit code: ${exit_code})..."

  local cleanup_failed=0

  # Step A: Stop disposable container ONLY if this specific run created it AND label matches
  if [ "${CREATED_BY_THIS_RUN:-0}" -eq 1 ]; then
    local check_res=0
    check_container_exists "${CONTAINER_NAME}" || check_res=$?

    if [ "$check_res" -eq 0 ]; then
      # Strict ownership verification: verify container label before stopping
      local actual_label
      actual_label=$(docker inspect --format "{{index .Config.Labels \"${CONTAINER_LABEL_KEY}\"}}" "${CONTAINER_NAME}" 2>/dev/null || true)
      if [ "${actual_label}" = "${RUN_ID}" ]; then
        echo "Stopping verified disposable container ${CONTAINER_NAME} (label: ${actual_label})..."
        docker stop "${CONTAINER_NAME}" >/dev/null 2>&1 || true
      else
        echo "CRITICAL SAFETY REFUSAL: Container ${CONTAINER_NAME} exists but ownership label mismatch (expected: ${RUN_ID}, found: '${actual_label}')! Refusing to stop it." >&2
        cleanup_failed=1
      fi
    fi

    # Poll up to 5s to verify --rm removal
    local removal_verified=0
    for i in $(seq 1 5); do
      check_res=0
      check_container_exists "${CONTAINER_NAME}" || check_res=$?
      if [ "$check_res" -eq 1 ]; then
        removal_verified=1
        break
      elif [ "$check_res" -eq 2 ]; then
        break
      fi
      sleep 1
    done

    if [ "$removal_verified" -eq 1 ]; then
      echo "Cleanup verified: Docker confirmed container '${CONTAINER_NAME}' was removed cleanly."
    elif [ "$check_res" -eq 2 ]; then
      echo "CLEANUP VERIFICATION FAILURE: Docker CLI/daemon error occurred; container '${CONTAINER_NAME}' removal status is UNKNOWN!" >&2
      cleanup_failed=1
    else
      echo "CLEANUP VERIFICATION FAILURE: Container '${CONTAINER_NAME}' still exists!" >&2
      cleanup_failed=1
    fi
  fi

  # Step B: Historical Backup Integrity Verification on EVERY exit path
  if [ "${BASELINE_COMPLETE:-0}" -eq 1 ]; then
    echo "Verifying historical backup integrity against known baseline..."
    local meta_mismatch=0

    if [ ! -f "${TARGET_BACKUP}" ]; then
      echo "CRITICAL SAFETY VIOLATION: Historical backup file is missing!" >&2
      meta_mismatch=1
    else
      local curr_sha256 curr_perms curr_size curr_mtime
      curr_sha256=$(sha256sum "${TARGET_BACKUP}" 2>/dev/null | awk '{print $1}' || true)
      curr_perms=$(stat -c "%a" "${TARGET_BACKUP}" 2>/dev/null || true)
      curr_size=$(stat -c "%s" "${TARGET_BACKUP}" 2>/dev/null || true)
      curr_mtime=$(stat -c "%Y" "${TARGET_BACKUP}" 2>/dev/null || true)

      if [ "${PRE_SHA256}" != "${curr_sha256}" ]; then
        echo "CRITICAL SAFETY VIOLATION: SHA-256 hash changed! (pre: ${PRE_SHA256}, post: ${curr_sha256})" >&2
        meta_mismatch=1
      fi
      if [ "${PRE_PERMS}" != "${curr_perms}" ]; then
        echo "CRITICAL SAFETY VIOLATION: Permissions changed! (pre: ${PRE_PERMS}, post: ${curr_perms})" >&2
        meta_mismatch=1
      fi
      if [ "${PRE_SIZE}" != "${curr_size}" ]; then
        echo "CRITICAL SAFETY VIOLATION: File size changed! (pre: ${PRE_SIZE}, post: ${curr_size})" >&2
        meta_mismatch=1
      fi
      if [ "${PRE_MTIME}" != "${curr_mtime}" ]; then
        echo "CRITICAL SAFETY VIOLATION: Modification time changed! (pre: ${PRE_MTIME}, post: ${curr_mtime})" >&2
        meta_mismatch=1
      fi

      if [ "$meta_mismatch" -eq 0 ]; then
        echo "Historical backup verified: SHA-256, permissions (0600), size (64886), and mtime unchanged."
      fi
    fi

    if [ "$meta_mismatch" -ne 0 ]; then
      cleanup_failed=1
    fi
  fi

  # Step C: Temporary directory cleanup
  if [ -z "${DRILL_TEMP_DIR:-}" ]; then
    echo "Temporary directory cleanup: Directory was never created; no cleanup needed."
  elif [ ! -d "${DRILL_TEMP_DIR}" ]; then
    echo "Temporary directory cleanup: Directory does not exist; no cleanup needed."
  else
    case "${DRILL_TEMP_DIR}" in
      /tmp/emmaus_restore_drill_*)
        rm -rf "${DRILL_TEMP_DIR}"
        ;;
      *)
        echo "CLEANUP ERROR: Unexpected temp dir path '${DRILL_TEMP_DIR}'. Refusing broad removal." >&2
        cleanup_failed=1
        ;;
    esac

    if [ -e "${DRILL_TEMP_DIR}" ]; then
      echo "CLEANUP VERIFICATION FAILURE: Temporary directory '${DRILL_TEMP_DIR}' still exists!" >&2
      cleanup_failed=1
    else
      echo "Cleanup verified: Temporary directory '${DRILL_TEMP_DIR}' successfully removed."
    fi
  fi

  # Step D: Exit Code and Success Resolution
  if [ "$exit_code" -ne 0 ]; then
    echo "Drill terminated with error or interrupt (exit code: ${exit_code})." >&2
    exit "$exit_code"
  elif [ "$cleanup_failed" -ne 0 ]; then
    echo "Drill execution completed, but cleanup verification failed!" >&2
    exit 1
  elif [ "${DRILL_EXECUTION_SUCCESS:-0}" -eq 1 ]; then
    echo "SUCCESS: Historical recovery drill verified successfully. Container removed, backup integrity verified, temporary resources cleaned."
  fi
  exit 0
}
trap cleanup EXIT

# ── 4. Verify Target Archive Against Known Baseline Before Any Action ──
echo "Asserting target archive matches known historical baseline values..."
if [ ! -f "${TARGET_BACKUP}" ]; then
  echo "CRITICAL PRE-FLIGHT ERROR: Target backup '${TARGET_BACKUP}' does not exist!" >&2
  exit 1
fi

PRE_SHA256=$(sha256sum "${TARGET_BACKUP}" | awk '{print $1}')
PRE_PERMS=$(stat -c "%a" "${TARGET_BACKUP}")
PRE_SIZE=$(stat -c "%s" "${TARGET_BACKUP}")
PRE_MTIME=$(stat -c "%Y" "${TARGET_BACKUP}")

BASELINE_MISMATCH=0
if [ "${PRE_SHA256}" != "${KNOWN_SHA256}" ]; then
  echo "PRE-FLIGHT VIOLATION: SHA-256 mismatch! Expected: ${KNOWN_SHA256}, Found: ${PRE_SHA256}" >&2
  BASELINE_MISMATCH=1
fi
if [ "${PRE_PERMS}" != "${KNOWN_PERMS}" ]; then
  echo "PRE-FLIGHT VIOLATION: Permissions mismatch! Expected: ${KNOWN_PERMS}, Found: ${PRE_PERMS}" >&2
  BASELINE_MISMATCH=1
fi
if [ "${PRE_SIZE}" != "${KNOWN_SIZE}" ]; then
  echo "PRE-FLIGHT VIOLATION: Size mismatch! Expected: ${KNOWN_SIZE}, Found: ${PRE_SIZE}" >&2
  BASELINE_MISMATCH=1
fi
if [ "${PRE_MTIME}" != "${KNOWN_MTIME}" ]; then
  echo "PRE-FLIGHT VIOLATION: Modification time mismatch! Expected: ${KNOWN_MTIME}, Found: ${PRE_MTIME}" >&2
  BASELINE_MISMATCH=1
fi

if [ "${BASELINE_MISMATCH}" -ne 0 ]; then
  echo "CRITICAL PRE-FLIGHT ABORT: Target archive does not match the known historical baseline!" >&2
  exit 1
fi

BASELINE_COMPLETE=1
echo "Pre-flight baseline verified: Target archive matches all 4 known values."

# ── 5. Pre-Flight Local Docker Image Verification ──
echo "Verifying local image postgres:16-alpine exists..."
if ! docker images --format '{{.Repository}}:{{.Tag}}' | grep -q '^postgres:16-alpine$'; then
  echo "CRITICAL PRE-FLIGHT ERROR: Required image postgres:16-alpine is missing locally! Aborting without downloading." >&2
  exit 1
fi
echo "Verified: postgres:16-alpine is present locally."

# ── 6. Pre-Flight Container Existence Check ──
echo "Pre-flight check: verifying container ${CONTAINER_NAME} does not exist..."
check_result=0
check_container_exists "${CONTAINER_NAME}" || check_result=$?

if [ "$check_result" -eq 0 ]; then
  echo "CRITICAL ERROR: A container named ${CONTAINER_NAME} already exists prior to drill!" >&2
  echo "Aborting immediately without modifying any container." >&2
  exit 1
elif [ "$check_result" -eq 2 ]; then
  echo "CRITICAL ERROR: Docker daemon/CLI error during pre-flight check!" >&2
  exit 1
fi

# ── 7. Create Dedicated Secure Temporary Directory & SQL Script ──
DRILL_TEMP_DIR=$(mktemp -d /tmp/emmaus_restore_drill_XXXXXX)
chmod 700 "${DRILL_TEMP_DIR}"
SQL_VERIFY_FILE="${DRILL_TEMP_DIR}/verify_schema_and_counts.sql"

echo "Writing verification queries and dynamic catalog assertions to ${SQL_VERIFY_FILE}..."
cat <<'EOF' > "${SQL_VERIFY_FILE}"
\set ON_ERROR_STOP on

\echo '=== Running Automated Database Integrity Assertions ==='

DO $$
DECLARE
  alembic_row_cnt int;
  rev text;
  tbl_cnt int;
  fk_cnt int;
  total_idx int;
  pk_idx int;
  uq_idx int;
  ord_idx int;
  fk_rec RECORD;
  join_clause text;
  all_not_null_clause text;
  any_null_clause text;
  any_not_null_clause text;
  null_parent_clause text;
  dyn_sql text;
  orphan_cnt bigint;
  invalid_partial_null_cnt bigint;
  total_fks_checked int := 0;
  child_col_name text;
  parent_col_name text;
  i int;
BEGIN
  -- 1. Alembic Version Assertion: exactly ONE row with revision 90369dfabd14
  SELECT count(*) INTO alembic_row_cnt FROM alembic_version;
  IF alembic_row_cnt <> 1 THEN
    RAISE EXCEPTION 'AUTOMATIC ASSERTION FAILURE: Alembic version table row count differs from expected! Expected exactly 1 row, Found: %', alembic_row_cnt;
  END IF;

  SELECT version_num INTO rev FROM alembic_version LIMIT 1;
  IF rev IS NULL OR rev <> '90369dfabd14' THEN
    RAISE EXCEPTION 'AUTOMATIC ASSERTION FAILURE: Alembic revision differs from expected! Expected: 90369dfabd14, Found: %', COALESCE(rev, 'NULL');
  END IF;
  RAISE NOTICE 'ASSERTION PASSED [1/5]: Alembic revision has exactly 1 row with version 90369dfabd14';

  -- 2. Base Table Count Assertion
  SELECT count(*) INTO tbl_cnt 
  FROM information_schema.tables 
  WHERE table_schema = 'public' AND table_type = 'BASE TABLE';
  IF tbl_cnt <> 23 THEN
    RAISE EXCEPTION 'AUTOMATIC ASSERTION FAILURE: Base table count differs from 23! Found: %', tbl_cnt;
  END IF;
  RAISE NOTICE 'ASSERTION PASSED [2/5]: Base table count is exactly 23';

  -- 3. Foreign-Key Constraint Count Assertion
  SELECT count(*) INTO fk_cnt 
  FROM information_schema.table_constraints
  WHERE constraint_type = 'FOREIGN KEY' AND table_schema = 'public';
  IF fk_cnt <> 45 THEN
    RAISE EXCEPTION 'AUTOMATIC ASSERTION FAILURE: Foreign-key count differs from 45! Found: %', fk_cnt;
  END IF;
  RAISE NOTICE 'ASSERTION PASSED [3/5]: Foreign-key constraint count is exactly 45';

  -- 4. Index Catalog Breakdown Assertion
  SELECT 
    count(*),
    count(*) FILTER (WHERE c.contype = 'p'),
    count(*) FILTER (WHERE c.contype = 'u'),
    count(*) FILTER (WHERE c.contype IS NULL)
  INTO total_idx, pk_idx, uq_idx, ord_idx
  FROM pg_index i
  JOIN pg_class idx ON idx.oid = i.indexrelid
  JOIN pg_class tbl ON tbl.oid = i.indrelid
  JOIN pg_namespace n ON n.oid = tbl.relnamespace
  LEFT JOIN pg_constraint c ON c.conindid = i.indexrelid
  WHERE n.nspname = 'public';

  IF total_idx <> 105 OR pk_idx <> 23 OR uq_idx <> 2 OR ord_idx <> 35 THEN
    RAISE EXCEPTION 'AUTOMATIC ASSERTION FAILURE: Index catalog breakdown mismatch! Total: % (exp 105), PK: % (exp 23), UQ: % (exp 2), Secondary: % (exp 35)',
      total_idx, pk_idx, uq_idx, ord_idx;
  END IF;
  RAISE NOTICE 'ASSERTION PASSED [4/5]: Indexes total exactly 105 (23 PK, 2 UQ constraints, 45 FK-support, 35 secondary)';

  -- 5. Dynamic Foreign-Key Orphan Checks (Catalog-Driven with MATCH Semantics)
  FOR fk_rec IN
    SELECT 
      c.conname AS fk_name,
      c.conrelid::regclass::text AS child_table,
      c.confrelid::regclass::text AS parent_table,
      c.conkey AS child_attnums,
      c.confkey AS parent_attnums,
      c.conrelid AS child_oid,
      c.confrelid AS parent_oid,
      c.confmatchtype AS match_type
    FROM pg_constraint c
    JOIN pg_namespace n ON n.oid = c.connamespace
    WHERE c.contype = 'f' AND n.nspname = 'public'
    ORDER BY c.conname
  LOOP
    join_clause := '';
    all_not_null_clause := '';
    any_null_clause := '';
    any_not_null_clause := '';
    null_parent_clause := '';

    FOR i IN 1..array_length(fk_rec.child_attnums, 1) LOOP
      SELECT attname INTO child_col_name FROM pg_attribute WHERE attrelid = fk_rec.child_oid AND attnum = fk_rec.child_attnums[i];
      SELECT attname INTO parent_col_name FROM pg_attribute WHERE attrelid = fk_rec.parent_oid AND attnum = fk_rec.parent_attnums[i];

      IF i > 1 THEN
        join_clause := join_clause || ' AND ';
        all_not_null_clause := all_not_null_clause || ' AND ';
        any_null_clause := any_null_clause || ' OR ';
        any_not_null_clause := any_not_null_clause || ' OR ';
        null_parent_clause := null_parent_clause || ' OR ';
      END IF;

      join_clause := join_clause || format('c.%I = p.%I', child_col_name, parent_col_name);
      all_not_null_clause := all_not_null_clause || format('c.%I IS NOT NULL', child_col_name);
      any_null_clause := any_null_clause || format('c.%I IS NULL', child_col_name);
      any_not_null_clause := any_not_null_clause || format('c.%I IS NOT NULL', child_col_name);
      null_parent_clause := null_parent_clause || format('p.%I IS NULL', parent_col_name);
    END LOOP;

    -- Evaluate based on confmatchtype ('s' = MATCH SIMPLE, 'f' = MATCH FULL)
    IF fk_rec.match_type = 's' THEN
      -- MATCH SIMPLE: Row is checked ONLY when ALL referencing columns are NOT NULL
      dyn_sql := format('SELECT count(*) FROM %s c LEFT JOIN %s p ON %s WHERE (%s) AND (%s)',
                        fk_rec.child_table, fk_rec.parent_table, join_clause, all_not_null_clause, null_parent_clause);
      EXECUTE dyn_sql INTO orphan_cnt;

      IF orphan_cnt > 0 THEN
        RAISE EXCEPTION 'AUTOMATIC ASSERTION FAILURE: Foreign key % (MATCH SIMPLE) on % referencing % has % orphaned records! Query: %',
          fk_rec.fk_name, fk_rec.child_table, fk_rec.parent_table, orphan_cnt, dyn_sql;
      END IF;

    ELSIF fk_rec.match_type = 'f' THEN
      -- MATCH FULL:
      -- 1. Check for invalid partially-NULL keys: (any IS NULL) AND (any IS NOT NULL)
      dyn_sql := format('SELECT count(*) FROM %s c WHERE (%s) AND (%s)',
                        fk_rec.child_table, any_null_clause, any_not_null_clause);
      EXECUTE dyn_sql INTO invalid_partial_null_cnt;

      IF invalid_partial_null_cnt > 0 THEN
        RAISE EXCEPTION 'AUTOMATIC ASSERTION FAILURE: Foreign key % (MATCH FULL) on % has % rows with invalid partially-NULL keys!',
          fk_rec.fk_name, fk_rec.child_table, invalid_partial_null_cnt;
      END IF;

      -- 2. Check for orphans among rows where all referencing columns are NOT NULL
      dyn_sql := format('SELECT count(*) FROM %s c LEFT JOIN %s p ON %s WHERE (%s) AND (%s)',
                        fk_rec.child_table, fk_rec.parent_table, join_clause, all_not_null_clause, null_parent_clause);
      EXECUTE dyn_sql INTO orphan_cnt;

      IF orphan_cnt > 0 THEN
        RAISE EXCEPTION 'AUTOMATIC ASSERTION FAILURE: Foreign key % (MATCH FULL) on % referencing % has % orphaned records! Query: %',
          fk_rec.fk_name, fk_rec.child_table, fk_rec.parent_table, orphan_cnt, dyn_sql;
      END IF;

    ELSE
      -- Fail closed for unsupported match types (e.g. 'p' MATCH PARTIAL)
      RAISE EXCEPTION 'AUTOMATIC ASSERTION FAILURE: Foreign key % has unsupported confmatchtype "%"!',
        fk_rec.fk_name, fk_rec.match_type;
    END IF;

    total_fks_checked := total_fks_checked + 1;
  END LOOP;

  IF total_fks_checked <> 45 THEN
    RAISE EXCEPTION 'AUTOMATIC ASSERTION FAILURE: Checked % foreign keys, expected 45!', total_fks_checked;
  END IF;

  RAISE NOTICE 'ASSERTION PASSED [5/5]: All % foreign keys verified dynamically from catalog; ZERO orphans found.', total_fks_checked;

END $$;

\echo '=== Table Summary and Row Counts ==='
SELECT table_name,
       (xpath('/row/cnt/text()', xml_count))[1]::text::int AS row_count
FROM (
  SELECT table_name,
         query_to_xml(format('SELECT count(*) AS cnt FROM %I', table_name), false, true, '') AS xml_count
  FROM information_schema.tables
  WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
) sub
ORDER BY table_name;
EOF

# ── 8. Create and Start Disposable In-Memory PostgreSQL 16 Container ──
echo "Creating ephemeral container ${CONTAINER_NAME} with ownership label ${CONTAINER_LABEL_KEY}=${RUN_ID}..."
if ! docker create \
  --rm \
  --name "${CONTAINER_NAME}" \
  --label "${CONTAINER_LABEL_KEY}=${RUN_ID}" \
  --network none \
  --tmpfs /var/lib/postgresql/data:rw,noexec,nosuid,size=512m \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_DB=postgres \
  -e POSTGRES_PASSWORD=disposable_verify_pass_2026 \
  postgres:16-alpine >/dev/null; then
  echo "CRITICAL ERROR: Failed to create disposable container ${CONTAINER_NAME}!" >&2
  exit 1
fi

# Set creation ownership flag immediately after create
CREATED_BY_THIS_RUN=1

echo "Starting container ${CONTAINER_NAME}..."
if ! docker start "${CONTAINER_NAME}" >/dev/null; then
  echo "CRITICAL ERROR: Failed to start disposable container ${CONTAINER_NAME}!" >&2
  exit 1
fi

# ── 9. Readiness Timeout Loop (Max 30s) ──
echo "Waiting for PostgreSQL engine to become ready (max 30s)..."
READY=0
for i in $(seq 1 30); do
  if docker exec "${CONTAINER_NAME}" pg_isready -U postgres -d postgres >/dev/null 2>&1; then
    READY=1
    echo "PostgreSQL engine ready after ${i}s."
    break
  fi
  sleep 1
done

if [ "$READY" -ne 1 ]; then
  echo "AUTOMATIC ASSERTION FAILURE: PostgreSQL failed to become ready within 30s. Halting drill." >&2
  exit 1
fi

# ── 10. Execute Restore Script in Isolated Test Mode ──
echo "Restoring historical backup in isolated test mode..."
POSTGRES_USER=postgres \
POSTGRES_DB=expert_platform \
POSTGRES_CONTAINER="${CONTAINER_NAME}" \
ENV_FILE=/dev/null \
/home/tsega/projects/expert-question-platform/scripts/restore_db.sh \
  --container "${CONTAINER_NAME}" \
  --file "${TARGET_BACKUP}" \
  --test-restore

# ── 11. Assert Exactly ONE Restored Database Exists ──
MATCHING_DBS=$(docker exec "${CONTAINER_NAME}" psql -U postgres -d postgres -t -A -c \
  "SELECT datname FROM pg_database WHERE datname LIKE 'emmaus_restore_test_%' ORDER BY datname;" 2>/dev/null | grep -v '^$' || true)

DB_COUNT=$(echo "${MATCHING_DBS}" | grep -c . || true)

if [ "${DB_COUNT}" -eq 0 ]; then
  echo "AUTOMATIC ASSERTION FAILURE: Zero restored databases matching 'emmaus_restore_test_%' found in container ${CONTAINER_NAME}!" >&2
  exit 1
elif [ "${DB_COUNT}" -gt 1 ]; then
  echo "AUTOMATIC ASSERTION FAILURE: Multiple restored databases matching 'emmaus_restore_test_%' found (count: ${DB_COUNT})! Expected exactly ONE. Databases found: ${MATCHING_DBS}" >&2
  exit 1
fi

TEST_DB="${MATCHING_DBS}"
echo "Verified: Exactly ONE restored test database detected: '${TEST_DB}'. Executing automated assertions..."

# ── 12. Execute Automated Assertions in Restored Database ──
if ! docker exec -i "${CONTAINER_NAME}" psql -v ON_ERROR_STOP=1 -U postgres -d "${TEST_DB}" < "${SQL_VERIFY_FILE}"; then
  echo "AUTOMATIC ASSERTION FAILURE: Database verification assertions failed on ${TEST_DB}!" >&2
  exit 1
fi

# Secondary Shell Assertions for Defense in Depth
echo "Running secondary shell assertions..."
ALEMBIC_ROW_COUNT=$(docker exec "${CONTAINER_NAME}" psql -U postgres -d "${TEST_DB}" -t -A -c "SELECT count(*) FROM alembic_version;" 2>/dev/null || true)
if [ "${ALEMBIC_ROW_COUNT}" != "1" ]; then
  echo "AUTOMATIC ASSERTION FAILURE: alembic_version table row count (${ALEMBIC_ROW_COUNT}) != 1" >&2
  exit 1
fi

ALEMBIC_REV=$(docker exec "${CONTAINER_NAME}" psql -U postgres -d "${TEST_DB}" -t -A -c "SELECT version_num FROM alembic_version LIMIT 1;" 2>/dev/null || true)
if [ "${ALEMBIC_REV}" != "90369dfabd14" ]; then
  echo "AUTOMATIC ASSERTION FAILURE: Alembic revision (${ALEMBIC_REV}) != 90369dfabd14" >&2
  exit 1
fi

TABLE_COUNT=$(docker exec "${CONTAINER_NAME}" psql -U postgres -d "${TEST_DB}" -t -A -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE';" 2>/dev/null || true)
if [ "${TABLE_COUNT}" != "23" ]; then
  echo "AUTOMATIC ASSERTION FAILURE: Base table count (${TABLE_COUNT}) != 23" >&2
  exit 1
fi

FK_COUNT=$(docker exec "${CONTAINER_NAME}" psql -U postgres -d "${TEST_DB}" -t -A -c "SELECT count(*) FROM information_schema.table_constraints WHERE constraint_type='FOREIGN KEY' AND table_schema='public';" 2>/dev/null || true)
if [ "${FK_COUNT}" != "45" ]; then
  echo "AUTOMATIC ASSERTION FAILURE: Foreign-key count (${FK_COUNT}) != 45" >&2
  exit 1
fi

# Mark execution success flag for the cleanup trap
DRILL_EXECUTION_SUCCESS=1
# Script exits 0; trap cleanup executes, verifies container removal, verifies backup integrity, verifies temp dir removal, and prints final SUCCESS
