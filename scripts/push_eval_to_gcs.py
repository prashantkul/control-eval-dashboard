#!/usr/bin/env python3
"""
Script to push .eval files to GCS bucket for ingestion via Pub/Sub.

Usage:
    python push_eval_to_gcs.py /path/to/file.eval
    python push_eval_to_gcs.py /path/to/directory  # Push all .eval files in directory

Environment variables:
    GCS_BUCKET_NAME: Target GCS bucket (default: magnetic-flare-254617-eval-files)
    GCS_PROJECT_ID: GCP project ID (default: magnetic-flare-254617)
"""

import argparse
import os
import sys
from pathlib import Path

from google.cloud import storage


def upload_eval_file(
    file_path: Path,
    bucket_name: str,
    project_id: str,
    prefix: str = "",
) -> str:
    """
    Upload a single .eval file to GCS.

    Args:
        file_path: Path to the .eval file
        bucket_name: GCS bucket name
        project_id: GCP project ID
        prefix: Optional prefix/folder in the bucket

    Returns:
        GCS URI of the uploaded file
    """
    client = storage.Client(project=project_id)
    bucket = client.bucket(bucket_name)

    # Construct blob path
    blob_name = f"{prefix}/{file_path.name}" if prefix else file_path.name
    blob_name = blob_name.lstrip("/")

    blob = bucket.blob(blob_name)
    blob.upload_from_filename(str(file_path))

    gcs_uri = f"gs://{bucket_name}/{blob_name}"
    print(f"Uploaded: {file_path} -> {gcs_uri}")
    return gcs_uri


def main():
    parser = argparse.ArgumentParser(
        description="Push .eval files to GCS for dashboard ingestion"
    )
    parser.add_argument(
        "path",
        type=str,
        help="Path to .eval file or directory containing .eval files",
    )
    parser.add_argument(
        "--bucket",
        type=str,
        default=os.environ.get("GCS_BUCKET_NAME", "magnetic-flare-254617-eval-files"),
        help="GCS bucket name",
    )
    parser.add_argument(
        "--project",
        type=str,
        default=os.environ.get("GCS_PROJECT_ID", "magnetic-flare-254617"),
        help="GCP project ID",
    )
    parser.add_argument(
        "--prefix",
        type=str,
        default="",
        help="Optional prefix/folder in the bucket (e.g., 'evals/2024')",
    )
    parser.add_argument(
        "--recursive",
        "-r",
        action="store_true",
        help="Recursively search for .eval files in directory",
    )

    args = parser.parse_args()
    path = Path(args.path)

    if not path.exists():
        print(f"Error: Path does not exist: {path}", file=sys.stderr)
        sys.exit(1)

    # Collect files to upload
    eval_files: list[Path] = []
    if path.is_file():
        if path.suffix == ".eval":
            eval_files.append(path)
        else:
            print(f"Error: Not an .eval file: {path}", file=sys.stderr)
            sys.exit(1)
    else:
        pattern = "**/*.eval" if args.recursive else "*.eval"
        eval_files = list(path.glob(pattern))

    if not eval_files:
        print(f"No .eval files found in: {path}", file=sys.stderr)
        sys.exit(1)

    print(f"Found {len(eval_files)} .eval file(s) to upload")
    print(f"Target bucket: gs://{args.bucket}/")
    print()

    # Upload files
    uploaded = 0
    failed = 0
    for eval_file in eval_files:
        try:
            upload_eval_file(
                eval_file,
                bucket_name=args.bucket,
                project_id=args.project,
                prefix=args.prefix,
            )
            uploaded += 1
        except Exception as e:
            print(f"Failed to upload {eval_file}: {e}", file=sys.stderr)
            failed += 1

    print()
    print(f"Summary: {uploaded} uploaded, {failed} failed")

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
