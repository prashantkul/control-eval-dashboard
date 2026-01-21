#!/bin/bash
# Setup script for Cloud Run deployment permissions
# Run this in Google Cloud Shell

set -e

PROJECT_ID="magnetic-flare-254617"
SERVICE_ACCOUNT="claude-code-astra@magnetic-flare-254617.iam.gserviceaccount.com"

echo "=== Enabling required APIs ==="
gcloud services enable run.googleapis.com --project=$PROJECT_ID
gcloud services enable artifactregistry.googleapis.com --project=$PROJECT_ID
gcloud services enable cloudbuild.googleapis.com --project=$PROJECT_ID

echo "=== Granting Cloud Run Admin ==="
gcloud projects add-iam-policy-binding $PROJECT_ID --member="serviceAccount:$SERVICE_ACCOUNT" --role="roles/run.admin"

echo "=== Granting Artifact Registry Admin ==="
gcloud projects add-iam-policy-binding $PROJECT_ID --member="serviceAccount:$SERVICE_ACCOUNT" --role="roles/artifactregistry.admin"

echo "=== Granting Cloud Build Editor ==="
gcloud projects add-iam-policy-binding $PROJECT_ID --member="serviceAccount:$SERVICE_ACCOUNT" --role="roles/cloudbuild.builds.editor"

echo "=== Granting Service Account User ==="
gcloud projects add-iam-policy-binding $PROJECT_ID --member="serviceAccount:$SERVICE_ACCOUNT" --role="roles/iam.serviceAccountUser"

echo "=== Done! All permissions granted ==="
