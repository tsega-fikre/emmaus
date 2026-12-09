#!/bin/bash
# ==============================================================================
# EMMAUS Platform — Production Deployment Script
# Usage: bash scripts/deploy.sh
# Requires: .env.production already filled in (see .env.production.example)
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="${PROJECT_ROOT}/.env.production"
NGINX_TEMPLATE="${PROJECT_ROOT}/nginx/production.conf"
NGINX_DEPLOYED="${PROJECT_ROOT}/nginx/production.deployed.conf"
COMPOSE_FILE="${PROJECT_ROOT}/docker-compose.prod.yml"

# ── 1. Pre-flight checks ──────────────────────────────────────────────────────
echo ""
echo "════════════════════════════════════════════════"
echo "  EMMAUS Platform — Production Deployment"
echo "════════════════════════════════════════════════"
echo ""

if [ ! -f "$ENV_FILE" ]; then
  echo "❌  ERROR: .env.production not found."
  echo "    Copy .env.production.example → .env.production and fill in all values."
  exit 1
fi

# Load production env vars
set -a
source "$ENV_FILE"
set +a

# Validate required variables
REQUIRED_VARS=(
  "DOMAIN" "SECRET_KEY" "POSTGRES_PASSWORD"
  "POSTGRES_USER" "POSTGRES_DB" "DATABASE_URL"
  "SYNC_DATABASE_URL" "TELEGRAM_BOT_TOKEN"
  "INITIAL_ADMIN_EMAIL" "INITIAL_ADMIN_PASSWORD"
)
MISSING=0
for VAR in "${REQUIRED_VARS[@]}"; do
  VALUE="${!VAR:-}"
  if [[ -z "$VALUE" || "$VALUE" == *"<REPLACE"* ]]; then
    echo "❌  Missing or unset variable: $VAR"
    MISSING=1
  fi
done
if [ "$MISSING" -eq 1 ]; then
  echo "    Please fill in all required values in .env.production"
  exit 1
fi

echo "✅  Pre-flight checks passed. Domain: ${DOMAIN}"
echo ""

# ── 2. Substitute domain into nginx config ────────────────────────────────────
echo "⚙️   Configuring nginx for domain: ${DOMAIN} ..."
sed "s/EMMAUS_DOMAIN_PLACEHOLDER/${DOMAIN}/g" "$NGINX_TEMPLATE" > "$NGINX_DEPLOYED"
# Point docker-compose prod to use the deployed (domain-substituted) nginx conf
# (The compose file references ./nginx/production.conf — symlink the deployed version)
cp "$NGINX_DEPLOYED" "$NGINX_TEMPLATE.active"
echo "✅  Nginx config ready."
echo ""

# ── 3. Issue SSL certificate (first run only) ─────────────────────────────────
# Start nginx on HTTP only temporarily to allow ACME challenge
echo "🔐  Checking SSL certificate ..."
CERT_PATH="/etc/letsencrypt/live/${DOMAIN}/fullchain.pem"

if docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" run --rm certbot certificates 2>&1 | grep -q "$DOMAIN"; then
  echo "✅  SSL certificate already exists for ${DOMAIN}."
else
  echo "⚠️   No certificate found. Issuing a new Let's Encrypt certificate..."
  echo "    (Temporarily starting only nginx for the ACME HTTP challenge)"

  # Bring up only nginx in HTTP-only mode for the challenge
  # Swap to a minimal HTTP-only nginx conf temporarily
  cat > /tmp/nginx_acme_only.conf <<ACMENGINX
server {
  listen 80;
  listen [::]:80;
  server_name ${DOMAIN};
  location /.well-known/acme-challenge/ {
    root /var/www/certbot;
    try_files \$uri =404;
  }
  location / { return 200 'ok'; }
}
ACMENGINX

  docker run --rm -d \
    --name emmaus_acme_nginx \
    -p 80:80 \
    -v "${PROJECT_ROOT}/nginx/certbot_var:/var/www/certbot" \
    -v "/tmp/nginx_acme_only.conf:/etc/nginx/conf.d/default.conf:ro" \
    nginx:alpine

  sleep 2

  docker run --rm \
    -v "expert_platform_certbot_etc:/etc/letsencrypt" \
    -v "${PROJECT_ROOT}/nginx/certbot_var:/var/www/certbot" \
    certbot/certbot certonly \
      --webroot \
      --webroot-path=/var/www/certbot \
      --email "${INITIAL_ADMIN_EMAIL}" \
      --agree-tos \
      --no-eff-email \
      -d "${DOMAIN}"

  docker stop emmaus_acme_nginx 2>/dev/null || true
  echo "✅  SSL certificate issued."
fi
echo ""

# ── 4. Build & start all services ────────────────────────────────────────────
echo "🐳  Building and starting all production containers..."
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" pull postgres redis 2>/dev/null || true
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" build --no-cache backend worker bot frontend
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" up -d

echo ""
echo "⏳  Waiting for services to become healthy..."
sleep 10

# ── 5. Run database migrations ────────────────────────────────────────────────
echo "🗄️   Running database migrations..."
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" exec -T backend \
  alembic upgrade head
echo "✅  Migrations complete."
echo ""

# ── 6. Health check ───────────────────────────────────────────────────────────
echo "🏥  Running health checks..."

BACKEND_HEALTH=$(docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" exec -T backend \
  curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health || echo "000")

if [ "$BACKEND_HEALTH" = "200" ]; then
  echo "✅  Backend is healthy."
else
  echo "⚠️   Backend health returned: ${BACKEND_HEALTH}. Check logs: docker compose -f docker-compose.prod.yml logs backend"
fi

echo ""
echo "════════════════════════════════════════════════"
echo "  🚀  Deployment complete!"
echo "════════════════════════════════════════════════"
echo ""
echo "  Dashboard:     https://${DOMAIN}"
echo "  API:           https://${DOMAIN}/api/v1/docs"
echo "  Telegram Bot:  https://t.me/jit_gibi_gubae_EmmausBot"
echo ""
echo "  NEXT STEPS:"
echo "  1. Log in to the dashboard and change the Super Admin password."
echo "  2. Create your departments, experts, and Sub Admins."
echo "  3. Send a test question via Telegram to verify end-to-end flow."
echo "  4. Set up automated daily backups (see BACKUP_AND_RESTORE.md):"
echo "     crontab -e → 0 2 * * * $(pwd)/scripts/backup_db.sh >> /var/log/emmaus-backup.log 2>&1"
echo ""

