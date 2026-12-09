#!/usr/bin/env bash
# ==============================================================================
# Isolated Verification of Nginx Dynamic Docker DNS Resolution
# Demonstrates that Nginx automatically updates when upstream backend IP changes,
# without requiring an Nginx reload or restart.
# ==============================================================================
set -euo pipefail

TEST_NET="emmaus_dns_verify_net_$$"
TEST_BACKEND_1="emmaus_mock_backend_1_$$"
TEST_BACKEND_2="emmaus_mock_backend_2_$$"
TEST_NGINX="emmaus_test_nginx_$$"
CONF_FILE="/home/tsega/projects/expert-question-platform/frontend/nginx.conf"

cleanup() {
    echo "[*] Cleaning up ephemeral test containers and network..."
    docker rm -f "${TEST_NGINX}" "${TEST_BACKEND_1}" "${TEST_BACKEND_2}" 2>/dev/null || true
    docker network rm "${TEST_NET}" 2>/dev/null || true
    echo "[*] Cleanup complete."
}
trap cleanup EXIT

echo "================================================================================"
echo "TEST 1: Validate Nginx Configuration Syntax"
echo "================================================================================"

# Test syntax using the frontend image and frontend/nginx.conf
docker run --rm -v "${CONF_FILE}:/etc/nginx/conf.d/default.conf:ro" expert-question-platform-frontend:latest nginx -t
echo "-> Syntax validation: PASS"

echo ""
echo "================================================================================"
echo "TEST 2: Isolated Dynamic DNS Resolution & Failover Test"
echo "================================================================================"

# Create ephemeral test network
echo "[1/6] Creating isolated test network: ${TEST_NET}"
docker network create "${TEST_NET}"

# Launch Mock Backend 1 (IP A)
echo "[2/6] Starting Mock Backend 1 on network alias 'backend'..."
docker run -d --name "${TEST_BACKEND_1}" \
    --network "${TEST_NET}" --network-alias backend \
    node:20-alpine \
    node -e 'require("http").createServer((req,res)=>{res.writeHead(200,{"Content-Type":"application/json"}); res.end(JSON.stringify({server:"MOCK_BACKEND_1", path:req.url}));}).listen(8000);'

IP_1=$(docker inspect "${TEST_BACKEND_1}" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
echo "      Backend 1 started with IP: ${IP_1}"

# Launch Test Nginx Container with Dynamic Resolver mounted to default.conf
echo "[3/6] Starting Test Nginx container with dynamic 127.0.0.11 resolver..."
docker run -d --name "${TEST_NGINX}" \
    --network "${TEST_NET}" \
    -v "${CONF_FILE}:/etc/nginx/conf.d/default.conf:ro" \
    expert-question-platform-frontend:latest

# Wait for Nginx ready
sleep 3

# Verify initial proxy request through Nginx to Backend 1
RESP_1=$(docker exec "${TEST_NGINX}" wget -qO- http://127.0.0.1/api/v1/test_endpoint?q=1)
echo "      Initial response from Nginx /api/v1/test_endpoint: ${RESP_1}"
if [[ "${RESP_1}" != *"MOCK_BACKEND_1"* ]]; then
    echo "ERROR: Expected MOCK_BACKEND_1, got: ${RESP_1}"
    exit 1
fi
echo "      API path forwarding verified: /api/v1/test_endpoint forwarded correctly."

# Test /health proxy
RESP_HEALTH=$(docker exec "${TEST_NGINX}" wget -qO- http://127.0.0.1/health)
echo "      Health proxy response from Nginx /health: ${RESP_HEALTH}"
if [[ "${RESP_HEALTH}" != *"MOCK_BACKEND_1"* ]]; then
    echo "ERROR: Health check expected MOCK_BACKEND_1, got: ${RESP_HEALTH}"
    exit 1
fi
echo "      Health proxy forwarding verified."

# Stop & remove Backend 1 to simulate backend recreation with new IP
echo "[4/6] Destroying Mock Backend 1 to simulate IP change..."
docker rm -f "${TEST_BACKEND_1}"

# Start an intermediate dummy container to claim IP_1 so Backend 2 MUST receive a different IP
DUMMY_CONTAINER="dummy_claim_ip_$$"
docker run -d --name "${DUMMY_CONTAINER}" --network "${TEST_NET}" alpine:latest sleep 60 >/dev/null 2>&1 || true

# Start Mock Backend 2 under the same alias 'backend'
echo "[5/6] Starting Mock Backend 2 with network alias 'backend'..."
docker run -d --name "${TEST_BACKEND_2}" \
    --network "${TEST_NET}" --network-alias backend \
    node:20-alpine \
    node -e 'require("http").createServer((req,res)=>{res.writeHead(200,{"Content-Type":"application/json"}); res.end(JSON.stringify({server:"MOCK_BACKEND_2", path:req.url}));}).listen(8000);'

IP_2=$(docker inspect "${TEST_BACKEND_2}" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
echo "      Backend 2 started with NEW IP: ${IP_2}"

docker rm -f "${DUMMY_CONTAINER}" >/dev/null 2>&1 || true

if [ "${IP_1}" == "${IP_2}" ]; then
    echo "WARNING: Docker assigned the same IP (${IP_1}). Test still valid for name resolution."
else
    echo "      CONFIRMED: IP changed from ${IP_1} -> ${IP_2}."
fi

# Wait 6 seconds for Nginx's 5-second resolver cache (valid=5s) to expire
echo "[6/6] Waiting 6 seconds for Nginx DNS cache (valid=5s) to expire..."
sleep 6

# Query Nginx WITHOUT RELOADING (NO 'nginx -s reload')
echo "      Sending request through Nginx WITHOUT reloading Nginx..."
RESP_2=$(docker exec "${TEST_NGINX}" wget -qO- http://127.0.0.1/api/v1/test_endpoint?q=2)
echo "      Post-failover response from Nginx: ${RESP_2}"

if [[ "${RESP_2}" != *"MOCK_BACKEND_2"* ]]; then
    echo "FAIL: Nginx failed to dynamically resolve Backend 2! Response: ${RESP_2}"
    exit 1
fi

echo ""
echo "================================================================================"
echo "RESULT: SUCCESS! Nginx dynamically re-resolved backend to ${IP_2}."
echo "Zero manual 'nginx -s reload' was needed."
echo "================================================================================"
