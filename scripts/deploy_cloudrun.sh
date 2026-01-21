#!/bin/bash
# Deploy backend to Cloud Run with CloudSQL
# Usage: ./deploy_cloudrun.sh [--setup-pubsub]

set -e

# Configuration - modify these as needed
PROJECT_ID="${GCP_PROJECT_ID:-magnetic-flare-254617}"
REGION="${GCP_REGION:-us-west1}"
SERVICE_NAME="${SERVICE_NAME:-eval-monitor-backend}"
GCS_BUCKET="${GCS_BUCKET_NAME:-magnetic-flare-254617-eval-files}"
PUBSUB_SUBSCRIPTION="${PUBSUB_SUBSCRIPTION_ID:-eval-file-ingestion-sub}"
IMAGE_NAME="us-west1-docker.pkg.dev/${PROJECT_ID}/eval-monitor/${SERVICE_NAME}"

# CloudSQL Configuration
CLOUDSQL_INSTANCE="${CLOUDSQL_INSTANCE:-eval-dashboard-db}"
CLOUDSQL_CONNECTION="${PROJECT_ID}:${REGION}:${CLOUDSQL_INSTANCE}"
DB_NAME="${DB_NAME:-eval_runs}"
DB_USER="${DB_USER:-postgres}"
DB_PASSWORD="${DB_PASSWORD:-}"  # Should be set via environment or secret

# Parse arguments
SETUP_PUBSUB=false
for arg in "$@"; do
  case $arg in
    --setup-pubsub)
      SETUP_PUBSUB=true
      shift
      ;;
  esac
done

echo "=== Configuration ==="
echo "Project ID: $PROJECT_ID"
echo "Region: $REGION"
echo "Service Name: $SERVICE_NAME"
echo "GCS Bucket: $GCS_BUCKET"
echo "CloudSQL Instance: $CLOUDSQL_INSTANCE"
echo "Image: $IMAGE_NAME"
echo ""

# Validate required variables
if [ -z "$DB_PASSWORD" ]; then
  echo "Error: DB_PASSWORD environment variable is required"
  exit 1
fi

# Ensure we're in the right directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(dirname "$SCRIPT_DIR")/backend"

if [ ! -f "$BACKEND_DIR/Dockerfile" ]; then
  echo "Error: Cannot find backend/Dockerfile"
  exit 1
fi

echo "=== Creating Artifact Registry repository (if not exists) ==="
gcloud artifacts repositories create eval-monitor \
  --repository-format=docker \
  --location=$REGION \
  --project=$PROJECT_ID \
  2>/dev/null || echo "Repository already exists"

echo "=== Building and pushing Docker image ==="
cd "$BACKEND_DIR"
gcloud builds submit \
  --tag "$IMAGE_NAME" \
  --project=$PROJECT_ID

# Build the DATABASE_URL for CloudSQL with Unix socket connection
# Format: postgresql://user:password@/dbname?host=/cloudsql/PROJECT:REGION:INSTANCE
DATABASE_URL="postgresql://${DB_USER}:${DB_PASSWORD}@/${DB_NAME}?host=/cloudsql/${CLOUDSQL_CONNECTION}"

echo "=== Deploying to Cloud Run ==="
gcloud run deploy $SERVICE_NAME \
  --image "$IMAGE_NAME" \
  --platform managed \
  --region $REGION \
  --project $PROJECT_ID \
  --allow-unauthenticated \
  --memory 1Gi \
  --cpu 1 \
  --min-instances 0 \
  --max-instances 10 \
  --add-cloudsql-instances "$CLOUDSQL_CONNECTION" \
  --set-env-vars "DATABASE_URL=$DATABASE_URL" \
  --set-env-vars "GCS_PROJECT_ID=$PROJECT_ID" \
  --set-env-vars "GCS_BUCKET_NAME=$GCS_BUCKET" \
  --set-env-vars "PUBSUB_PROJECT_ID=$PROJECT_ID" \
  --set-env-vars "PUBSUB_SUBSCRIPTION_ID=$PUBSUB_SUBSCRIPTION" \
  --set-env-vars "TEMP_DOWNLOAD_DIR=/tmp/eval_downloads"

# Get the service URL
SERVICE_URL=$(gcloud run services describe $SERVICE_NAME \
  --platform managed \
  --region $REGION \
  --project $PROJECT_ID \
  --format 'value(status.url)')

echo ""
echo "=== Deployment complete ==="
echo "Service URL: $SERVICE_URL"
echo "API docs: ${SERVICE_URL}/docs"

# Optionally set up Pub/Sub push subscription
if [ "$SETUP_PUBSUB" = true ]; then
  echo ""
  echo "=== Setting up Pub/Sub push subscription ==="

  TOPIC_NAME="${PUBSUB_TOPIC:-eval-file-uploads}"
  PUSH_ENDPOINT="${SERVICE_URL}/api/pubsub/push"

  # Create topic if not exists
  gcloud pubsub topics create $TOPIC_NAME \
    --project=$PROJECT_ID \
    2>/dev/null || echo "Topic already exists"

  # Create or update push subscription
  gcloud pubsub subscriptions create $PUBSUB_SUBSCRIPTION \
    --topic=$TOPIC_NAME \
    --push-endpoint=$PUSH_ENDPOINT \
    --ack-deadline=60 \
    --project=$PROJECT_ID \
    2>/dev/null || \
  gcloud pubsub subscriptions update $PUBSUB_SUBSCRIPTION \
    --push-endpoint=$PUSH_ENDPOINT \
    --project=$PROJECT_ID

  echo "Pub/Sub subscription configured to push to: $PUSH_ENDPOINT"
  echo ""
  echo "To trigger ingestion when files are uploaded to GCS, set up a"
  echo "GCS notification to publish to the '$TOPIC_NAME' topic:"
  echo ""
  echo "  gsutil notification create -t $TOPIC_NAME -f json gs://$GCS_BUCKET"
fi

echo ""
echo "=== CloudSQL Setup (if not already done) ==="
echo "Run these commands once to set up CloudSQL:"
echo ""
echo "  # Create instance"
echo "  gcloud sql instances create $CLOUDSQL_INSTANCE \\"
echo "    --database-version=POSTGRES_15 \\"
echo "    --tier=db-f1-micro \\"
echo "    --region=$REGION \\"
echo "    --project=$PROJECT_ID"
echo ""
echo "  # Create database"
echo "  gcloud sql databases create $DB_NAME --instance=$CLOUDSQL_INSTANCE --project=$PROJECT_ID"
echo ""
echo "  # Create user"
echo "  gcloud sql users create $DB_USER --instance=$CLOUDSQL_INSTANCE --password=<password> --project=$PROJECT_ID"
echo ""

echo "=== Quick test ==="
echo "curl ${SERVICE_URL}/api/health"
curl -s "${SERVICE_URL}/api/health" || echo "(service may need a moment to start)"
