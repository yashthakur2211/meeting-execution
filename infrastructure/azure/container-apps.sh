#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Deploy Meeting Execution Platform to Azure Container Apps
#
# Prerequisites:
#   - Azure CLI installed and logged in (az login)
#   - Docker image pushed to Azure Container Registry (ACR)
#   - Azure PostgreSQL Flexible Server provisioned
#   - Azure Cache for Redis provisioned
#
# Usage:
#   chmod +x infrastructure/azure/container-apps.sh
#   ./infrastructure/azure/container-apps.sh
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

# ── Configuration — edit these ────────────────────────────────────────────────
RESOURCE_GROUP="${RESOURCE_GROUP:-meeting-platform-rg}"
LOCATION="${LOCATION:-eastus}"
ENVIRONMENT_NAME="${ENVIRONMENT_NAME:-meeting-platform-env}"
ACR_NAME="${ACR_NAME:-meetingplatformacr}"        # Must be globally unique
IMAGE_TAG="${IMAGE_TAG:-latest}"

# Azure managed service hostnames (set after provisioning)
PG_SERVER="${PG_SERVER}"                           # e.g. meeting-pg.postgres.database.azure.com
PG_USER="${PG_USER}"                               # e.g. pgadmin
PG_PASSWORD="${PG_PASSWORD}"
PG_DB="${PG_DB:-meeting_platform}"

REDIS_HOST="${REDIS_HOST}"                         # e.g. meeting-redis.redis.cache.windows.net
REDIS_PASSWORD="${REDIS_PASSWORD}"

SECRET_KEY="${SECRET_KEY}"
FRONTEND_URL="${FRONTEND_URL}"

AZURE_SPEECH_KEY="${AZURE_SPEECH_KEY}"
AZURE_SPEECH_REGION="${AZURE_SPEECH_REGION:-eastus}"
AZURE_OPENAI_ENDPOINT="${AZURE_OPENAI_ENDPOINT}"
AZURE_OPENAI_KEY="${AZURE_OPENAI_KEY}"
AZURE_OPENAI_DEPLOYMENT="${AZURE_OPENAI_DEPLOYMENT:-gpt-4o}"
AZURE_STORAGE_CONNECTION_STRING="${AZURE_STORAGE_CONNECTION_STRING}"
AZURE_STORAGE_CONTAINER="${AZURE_STORAGE_CONTAINER:-recordings}"
AZURE_COMMUNICATION_CONNECTION_STRING="${AZURE_COMMUNICATION_CONNECTION_STRING:-}"
AZURE_COMMUNICATION_SENDER="${AZURE_COMMUNICATION_SENDER:-}"

# ── Derived connection strings ─────────────────────────────────────────────────
DATABASE_URL="postgresql+asyncpg://${PG_USER}:${PG_PASSWORD}@${PG_SERVER}:5432/${PG_DB}"
REDIS_URL="rediss://:${REDIS_PASSWORD}@${REDIS_HOST}:6380/0"
IMAGE="${ACR_NAME}.azurecr.io/meeting-backend:${IMAGE_TAG}"

# ── Common env vars passed to all backend containers ──────────────────────────
COMMON_ENV=(
  "ENV=production"
  "DATABASE_URL=${DATABASE_URL}"
  "REDIS_URL=${REDIS_URL}"
  "SECRET_KEY=${SECRET_KEY}"
  "FRONTEND_URL=${FRONTEND_URL}"
  "TASK_TOKEN_EXPIRY_DAYS=7"
  "AZURE_SPEECH_KEY=${AZURE_SPEECH_KEY}"
  "AZURE_SPEECH_REGION=${AZURE_SPEECH_REGION}"
  "AZURE_OPENAI_ENDPOINT=${AZURE_OPENAI_ENDPOINT}"
  "AZURE_OPENAI_KEY=${AZURE_OPENAI_KEY}"
  "AZURE_OPENAI_DEPLOYMENT=${AZURE_OPENAI_DEPLOYMENT}"
  "AZURE_STORAGE_CONNECTION_STRING=${AZURE_STORAGE_CONNECTION_STRING}"
  "AZURE_STORAGE_CONTAINER=${AZURE_STORAGE_CONTAINER}"
  "AZURE_COMMUNICATION_CONNECTION_STRING=${AZURE_COMMUNICATION_CONNECTION_STRING}"
  "AZURE_COMMUNICATION_SENDER=${AZURE_COMMUNICATION_SENDER}"
)

echo "==> Creating resource group: ${RESOURCE_GROUP}"
az group create \
  --name "${RESOURCE_GROUP}" \
  --location "${LOCATION}" \
  --output none

echo "==> Creating Container Apps environment: ${ENVIRONMENT_NAME}"
az containerapp env create \
  --name "${ENVIRONMENT_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --location "${LOCATION}" \
  --output none

echo "==> Running Alembic migrations (one-shot job)"
az containerapp job create \
  --name "meeting-migrate" \
  --resource-group "${RESOURCE_GROUP}" \
  --environment "${ENVIRONMENT_NAME}" \
  --trigger-type Manual \
  --replica-timeout 300 \
  --image "${IMAGE}" \
  --registry-server "${ACR_NAME}.azurecr.io" \
  --command "alembic" "upgrade" "head" \
  --env-vars "${COMMON_ENV[@]}" \
  --output none

az containerapp job start \
  --name "meeting-migrate" \
  --resource-group "${RESOURCE_GROUP}" \
  --output none

echo "==> Waiting for migration to complete..."
sleep 30

echo "==> Deploying FastAPI backend"
az containerapp create \
  --name "meeting-backend" \
  --resource-group "${RESOURCE_GROUP}" \
  --environment "${ENVIRONMENT_NAME}" \
  --image "${IMAGE}" \
  --registry-server "${ACR_NAME}.azurecr.io" \
  --target-port 8000 \
  --ingress external \
  --min-replicas 1 \
  --max-replicas 3 \
  --cpu 0.5 \
  --memory 1.0Gi \
  --env-vars "${COMMON_ENV[@]}" \
  --output none

echo "==> Deploying Celery worker"
az containerapp create \
  --name "meeting-worker" \
  --resource-group "${RESOURCE_GROUP}" \
  --environment "${ENVIRONMENT_NAME}" \
  --image "${IMAGE}" \
  --registry-server "${ACR_NAME}.azurecr.io" \
  --ingress none \
  --min-replicas 1 \
  --max-replicas 2 \
  --cpu 1.0 \
  --memory 2.0Gi \
  --command "celery" \
  --args "-A,app.core.celery_app,worker,-Q,pipeline\\,email\\,celery,--loglevel=info,--concurrency=4" \
  --env-vars "${COMMON_ENV[@]}" \
  --output none

echo "==> Deploying Celery Beat scheduler"
az containerapp create \
  --name "meeting-beat" \
  --resource-group "${RESOURCE_GROUP}" \
  --environment "${ENVIRONMENT_NAME}" \
  --image "${IMAGE}" \
  --registry-server "${ACR_NAME}.azurecr.io" \
  --ingress none \
  --min-replicas 1 \
  --max-replicas 1 \
  --cpu 0.25 \
  --memory 0.5Gi \
  --command "celery" \
  --args "-A,app.core.celery_app,beat,--loglevel=info" \
  --env-vars "${COMMON_ENV[@]}" \
  --output none

echo ""
echo "==> Deployment complete!"
echo ""
BACKEND_URL=$(az containerapp show \
  --name "meeting-backend" \
  --resource-group "${RESOURCE_GROUP}" \
  --query "properties.configuration.ingress.fqdn" \
  --output tsv)
echo "    Backend URL : https://${BACKEND_URL}"
echo ""
echo "Next steps:"
echo "  1. Point FRONTEND_URL to your frontend deployment"
echo "  2. Deploy the frontend (Azure Static Web Apps or Nginx Container App)"
echo "  3. Set up a custom domain + managed TLS in the Container Apps environment"
