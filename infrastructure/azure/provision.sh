#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Provision Azure managed services for the Meeting Execution Platform
#
# Provisions:
#   1. Azure Container Registry (ACR)
#   2. Azure Database for PostgreSQL Flexible Server
#   3. Azure Cache for Redis
#
# Run ONCE before deploying the application.
# Usage:
#   chmod +x infrastructure/azure/provision.sh
#   ./infrastructure/azure/provision.sh
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

# ── Configuration — edit these ────────────────────────────────────────────────
RESOURCE_GROUP="${RESOURCE_GROUP:-meeting-platform-rg}"
LOCATION="${LOCATION:-eastus}"

# PostgreSQL
PG_SERVER_NAME="${PG_SERVER_NAME:-meeting-pg}"      # Must be globally unique
PG_ADMIN_USER="${PG_ADMIN_USER:-pgadmin}"
PG_ADMIN_PASSWORD="${PG_ADMIN_PASSWORD:?Set PG_ADMIN_PASSWORD}"
PG_DB_NAME="${PG_DB_NAME:-meeting_platform}"
PG_SKU="${PG_SKU:-Standard_B1ms}"                   # Burstable B1ms (~$15/mo)
PG_VERSION="${PG_VERSION:-15}"

# Redis
REDIS_NAME="${REDIS_NAME:-meeting-redis}"            # Must be globally unique
REDIS_SKU="${REDIS_SKU:-Basic}"                      # Basic C0 (~$16/mo)
REDIS_FAMILY="${REDIS_FAMILY:-C}"
REDIS_CAPACITY="${REDIS_CAPACITY:-0}"

# Container Registry
ACR_NAME="${ACR_NAME:-meetingplatformacr}"           # Must be globally unique, alphanumeric
ACR_SKU="${ACR_SKU:-Basic}"

# ─────────────────────────────────────────────────────────────────────────────

echo "==> Resource group: ${RESOURCE_GROUP} (${LOCATION})"
az group create \
  --name "${RESOURCE_GROUP}" \
  --location "${LOCATION}" \
  --output none

# ── Azure Container Registry ──────────────────────────────────────────────────
echo "==> Creating Azure Container Registry: ${ACR_NAME}"
az acr create \
  --name "${ACR_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --sku "${ACR_SKU}" \
  --admin-enabled true \
  --output none

ACR_LOGIN_SERVER=$(az acr show --name "${ACR_NAME}" --query loginServer --output tsv)
echo "    ACR Login Server: ${ACR_LOGIN_SERVER}"

# ── Azure Database for PostgreSQL Flexible Server ─────────────────────────────
echo "==> Creating PostgreSQL Flexible Server: ${PG_SERVER_NAME}"
az postgres flexible-server create \
  --name "${PG_SERVER_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --location "${LOCATION}" \
  --admin-user "${PG_ADMIN_USER}" \
  --admin-password "${PG_ADMIN_PASSWORD}" \
  --sku-name "${PG_SKU}" \
  --tier Burstable \
  --version "${PG_VERSION}" \
  --storage-size 32 \
  --public-access 0.0.0.0 \
  --output none

echo "==> Creating database: ${PG_DB_NAME}"
az postgres flexible-server db create \
  --server-name "${PG_SERVER_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --database-name "${PG_DB_NAME}" \
  --output none

PG_HOST="${PG_SERVER_NAME}.postgres.database.azure.com"
echo "    PostgreSQL host: ${PG_HOST}"

# ── Azure Cache for Redis ──────────────────────────────────────────────────────
echo "==> Creating Azure Cache for Redis: ${REDIS_NAME}"
az redis create \
  --name "${REDIS_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --location "${LOCATION}" \
  --sku "${REDIS_SKU}" \
  --vm-size "${REDIS_FAMILY}${REDIS_CAPACITY}" \
  --output none

REDIS_HOST=$(az redis show \
  --name "${REDIS_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --query hostName --output tsv)

REDIS_KEY=$(az redis list-keys \
  --name "${REDIS_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --query primaryKey --output tsv)

echo "    Redis host: ${REDIS_HOST}"

# ── Print connection strings ───────────────────────────────────────────────────
echo ""
echo "════════════════════════════════════════════════════════════"
echo "  Provisioning complete! Add these to your .env.azure file:"
echo "════════════════════════════════════════════════════════════"
echo ""
echo "DATABASE_URL=postgresql+asyncpg://${PG_ADMIN_USER}:${PG_ADMIN_PASSWORD}@${PG_HOST}:5432/${PG_DB_NAME}"
echo "REDIS_URL=rediss://:${REDIS_KEY}@${REDIS_HOST}:6380/0"
echo "ACR_NAME=${ACR_NAME}"
echo "PG_SERVER=${PG_HOST}"
echo ""
echo "Build and push your Docker image:"
echo "  az acr login --name ${ACR_NAME}"
echo "  docker build -t ${ACR_LOGIN_SERVER}/meeting-backend:latest ./backend"
echo "  docker push ${ACR_LOGIN_SERVER}/meeting-backend:latest"
echo ""
echo "Then run: ./infrastructure/azure/container-apps.sh"
