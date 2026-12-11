import os
from pathlib import Path


def upload_evidence(file_path):
    bucket = os.getenv("AWS_S3_BUCKET")
    if not bucket:
        return False

    try:
        import boto3
        path = Path(file_path)
        client = boto3.client("s3", region_name=os.getenv("AWS_REGION") or None)
        client.upload_file(str(path), bucket, f"intrusion-evidence/{path.name}")
        return True
    except Exception as exc:
        print("Cloud backup failed:", exc)
        return False
