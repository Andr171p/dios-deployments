"""Create DIOS Object Storage buckets in Yandex Cloud.

Reads credentials from the environment (never from Git):

  YANDEX_CLOUD_ACCESS_KEY_ID
  YANDEX_CLOUD_SECRET_ACCESS_KEY

Optional:

  YANDEX_CLOUD_ENDPOINT   default https://storage.yandexcloud.net
  YANDEX_CLOUD_REGION     default ru-central1
"""

from __future__ import annotations

import os
import sys

import boto3  # type: ignore[import-untyped]
from botocore.client import Config  # type: ignore[import-untyped]

BUCKETS = ("dio-stage-data", "dio-demo-data", "dio-prod-data")


def main() -> int:
    access_key = os.environ.get("YANDEX_CLOUD_ACCESS_KEY_ID", "").strip()
    secret_key = os.environ.get("YANDEX_CLOUD_SECRET_ACCESS_KEY", "").strip()
    endpoint = os.environ.get("YANDEX_CLOUD_ENDPOINT", "https://storage.yandexcloud.net").strip()
    region = os.environ.get("YANDEX_CLOUD_REGION", "ru-central1").strip()

    if not access_key or not secret_key:
        print("Set YANDEX_CLOUD_ACCESS_KEY_ID and YANDEX_CLOUD_SECRET_ACCESS_KEY", file=sys.stderr)
        return 1

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )

    existing = {bucket["Name"] for bucket in client.list_buckets().get("Buckets", [])}
    for name in BUCKETS:
        if name in existing:
            print(f"keep {name}")
            continue
        client.create_bucket(Bucket=name)
        print(f"created {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
