#!/usr/bin/env bash
set -euo pipefail

: "${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT to your Google Cloud project ID first}"

REGION="${CLOUD_RUN_REGION:-europe-west3}"
SERVICE="${CLOUD_RUN_SERVICE:-kamupusula}"
RUNTIME_SA="kamupusula-runtime@${GOOGLE_CLOUD_PROJECT}.iam.gserviceaccount.com"

echo "Project: ${GOOGLE_CLOUD_PROJECT}"
echo "Region:  ${REGION}"
echo "Service: ${SERVICE}"
echo
echo "This script creates/updates Google Cloud resources and deploys the app."
echo "Cloud Run usage beyond the free quota, Cloud Build, Artifact Registry, logs, and network egress may incur charges."
echo "A billing account must already be enabled on the project."
read -r -p "Continue with deployment? Type DEPLOY to continue: " approval
[[ "${approval}" == "DEPLOY" ]] || { echo "Cancelled."; exit 1; }

gcloud config set project "${GOOGLE_CLOUD_PROJECT}" >/dev/null
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com

if ! gcloud iam service-accounts describe "${RUNTIME_SA}" >/dev/null 2>&1; then
  gcloud iam service-accounts create kamupusula-runtime \
    --display-name="KamuPusula Cloud Run runtime"
fi

# Keep secrets out of source control and deploy logs. Create these Secret Manager
# secrets with the exact existing Render values before running this script.
SECRETS=(
  kamupusula-database-url
  kamupusula-admin-password
  kamupusula-admin-token
  kamupusula-session-secret
  kariyer-ingest-token
)
for secret in "${SECRETS[@]}"; do
  if ! gcloud secrets describe "${secret}" >/dev/null 2>&1; then
    echo "Missing Secret Manager secret: ${secret}"
    echo "Create it using the current Render value, then rerun this script."
    exit 2
  fi
  gcloud secrets add-iam-policy-binding "${secret}" \
    --member="serviceAccount:${RUNTIME_SA}" \
    --role="roles/secretmanager.secretAccessor" >/dev/null
done

OPTIONAL_FEED_SECRET=""
if gcloud secrets describe kariyer-kapisi-feed-url >/dev/null 2>&1; then
  gcloud secrets add-iam-policy-binding kariyer-kapisi-feed-url \
    --member="serviceAccount:${RUNTIME_SA}" \
    --role="roles/secretmanager.secretAccessor" >/dev/null
  OPTIONAL_FEED_SECRET=",KARIYER_KAPISI_FEED_URL=kariyer-kapisi-feed-url:latest"
fi

gcloud run deploy "${SERVICE}" \
  --source . \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --service-account "${RUNTIME_SA}" \
  --cpu 1 \
  --memory 1Gi \
  --concurrency 40 \
  --timeout 300 \
  --min 0 \
  --max 2 \
  --set-secrets="DATABASE_URL=kamupusula-database-url:latest,KAMUPUSULA_ADMIN_PASSWORD=kamupusula-admin-password:latest,KAMUPUSULA_ADMIN_TOKEN=kamupusula-admin-token:latest,KAMUPUSULA_SESSION_SECRET=kamupusula-session-secret:latest,KARIYER_INGEST_TOKEN=kariyer-ingest-token:latest${OPTIONAL_FEED_SECRET}" \
  --set-env-vars="KAMUPUSULA_ENABLE_UNAUTHENTICATED_USER_ROUTES=false,KAMUPUSULA_AUTO_SCAN_ENABLED=false,KAMUPUSULA_AI_ENABLED=false,KAMUPUSULA_SCAN_INTERVAL_SECONDS=3600"

SERVICE_URL="$(gcloud run services describe "${SERVICE}" --region "${REGION}" --format="value(status.url)")"
# Regenerate canonical URLs, sitemap and SEO metadata against the final Cloud Run URL.
gcloud run services update "${SERVICE}" --region "${REGION}" --update-env-vars="SITE_URL=${SERVICE_URL}" >/dev/null

echo
echo "Deployment request completed. Verify /health, /docs, /, /ilanlar/ and /admin."
echo "${SERVICE_URL}"
