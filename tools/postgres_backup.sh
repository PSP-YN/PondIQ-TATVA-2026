#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${DATABASE_URL:?Set DATABASE_URL to the PostgreSQL source database}"
: "${BACKUP_AGE_RECIPIENT:?Set BACKUP_AGE_RECIPIENT to an age public recipient}"
: "${BACKUP_S3_BUCKET:?Set BACKUP_S3_BUCKET to a private S3 bucket name}"
: "${AWS_REGION:?Set AWS_REGION}"
command -v python3 >/dev/null
command -v age >/dev/null
python3 - <<'PYURL'
import os
from tools.postgres_backup import parse_database_url
settings = parse_database_url(os.environ["DATABASE_URL"])
if settings["sslmode"] not in {"require", "verify-ca", "verify-full"}:
    raise SystemExit("DATABASE_URL must require TLS (append ?sslmode=require)")
PYURL
command -v aws >/dev/null
AWS_ENDPOINT_ARGS=()
if [[ -n "${AWS_ENDPOINT_URL:-}" ]]; then AWS_ENDPOINT_ARGS=(--endpoint-url "$AWS_ENDPOINT_URL"); fi
workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
plain="$workdir/pondiq-${stamp}.dump"
encrypted="$workdir/pondiq-${stamp}.dump.age"
PONDIQ_BACKUP_DATABASE_URL="$DATABASE_URL" python3 tools/postgres_backup.py backup --output "$plain"
test -s "$plain"
age --encrypt --recipient "$BACKUP_AGE_RECIPIENT" --output "$encrypted" "$plain"
sha256sum "$encrypted" | awk '{print $1}' > "$encrypted.sha256"
object="s3://${BACKUP_S3_BUCKET%/}/pondiq/postgres/pondiq-${stamp}.dump.age"
aws s3 cp "$encrypted" "$object" --region "$AWS_REGION" "${AWS_ENDPOINT_ARGS[@]}" --sse AES256 --only-show-errors
aws s3 cp "$encrypted.sha256" "$object.sha256" --region "$AWS_REGION" "${AWS_ENDPOINT_ARGS[@]}" --sse AES256 --only-show-errors
printf 'Encrypted PostgreSQL backup uploaded: %s\n' "$object"
