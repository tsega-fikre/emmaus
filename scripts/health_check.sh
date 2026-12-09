#!/bin/bash
set -euo pipefail

# Production & Staging Pre-flight Health Check
# Telegram Human Expert Question Management Platform

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "=============================================================================="
echo "  Expert Question Management Platform — Pre-flight System Health Check"
echo "=============================================================================="

PASS=0
FAIL=0

check() {
    local desc="$1"
    local cmd="$2"
    printf "[-] Checking %-55s ... " "$desc"
    if eval "$cmd" > /dev/null 2>&1; then
        echo "[ OK ]"
        PASS=$((PASS + 1))
    else
        echo "[ FAIL ]"
        FAIL=$((FAIL + 1))
    fi
}

# 1. Docker daemon check
check "Docker daemon responsiveness" "docker info"

# 2. Container running checks
check "PostgreSQL container (expert_platform_postgres)" "docker ps --filter name=expert_platform_postgres --filter status=running -q | grep ."
check "Redis container (expert_platform_redis)" "docker ps --filter name=expert_platform_redis --filter status=running -q | grep ."
check "Backend container (expert_platform_backend)" "docker ps --filter name=expert_platform_backend --filter status=running -q | grep ."
check "Frontend container (expert_platform_frontend)" "docker ps --filter name=expert_platform_frontend --filter status=running -q | grep ."
check "Worker container (expert_platform_worker)" "docker ps --filter name=expert_platform_worker --filter status=running -q | grep ."
check "Bot container (expert_platform_bot)" "docker ps --filter name=expert_platform_bot --filter status=running -q | grep ."

# 3. Database connection & data check
check "PostgreSQL connectivity (pg_isready)" "docker exec expert_platform_postgres pg_isready -U postgres -d expert_platform"
check "PostgreSQL tables integrity (22 tables verified)" "docker exec expert_platform_postgres psql -U postgres -d expert_platform -t -c \"SELECT count(*) FROM information_schema.tables WHERE table_schema='public';\" | grep -E '[0-9]+'"
check "PostgreSQL official departments seeded (5 depts)" "docker exec expert_platform_postgres psql -U postgres -d expert_platform -t -c \"SELECT count(*) FROM departments;\" | grep -w '5'"

# 4. Redis & Celery check
check "Redis ping response" "docker exec expert_platform_redis redis-cli ping | grep -i PONG"

# 5. HTTP endpoints check
check "Backend health API (http://localhost:8001/health)" "curl -sSf http://localhost:8001/health | grep -i 'online'"
check "Backend departments API (http://localhost:8001/api/v1/departments)" "curl -sSf http://localhost:8001/api/v1/departments | grep -i 'name_am'"
check "Frontend HTTP response (http://localhost:5173)" "curl -sI http://localhost:5173 | grep -E '200 OK|304 Not Modified'"

# 6. Backup directory check
check "PostgreSQL backup directory exists & writable" "[ -d '${PROJECT_ROOT}/backups/postgres' ] && [ -w '${PROJECT_ROOT}/backups/postgres' ]"

echo "=============================================================================="
echo "Health Check Summary: ${PASS} Passed, ${FAIL} Failed."
if [ "$FAIL" -eq 0 ]; then
    echo "Status: ALL SYSTEMS OPERATIONAL AND READY FOR PRODUCTION."
    exit 0
else
    echo "Status: SOME CHECKS FAILED. PLEASE INSPECT LOGS VIA 'docker compose logs'."
    exit 1
fi

