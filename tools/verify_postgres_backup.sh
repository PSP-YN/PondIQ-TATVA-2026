#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${BACKUP_S3_BUCKET:?Set BACKUP_S3_BUCKET}"
: "${AWS_REGION:?Set AWS_REGION}"
: "${BACKUP_AGE_IDENTITY_FILE:?Set BACKUP_AGE_IDENTITY_FILE to a protected age identity file}"
: "${PGHOST:?Set PGHOST for the disposable restore database}"
: "${PGUSER:?Set PGUSER for the disposable restore database}"
: "${PGPASSWORD:?Set PGPASSWORD for the disposable restore database}"
command -v age >/dev/null
command -v aws >/dev/null
command -v pg_restore >/dev/null
AWS_ENDPOINT_ARGS=()
if [[ -n "${AWS_ENDPOINT_URL:-}" ]]; then AWS_ENDPOINT_ARGS=(--endpoint-url "$AWS_ENDPOINT_URL"); fi
workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT
latest="$(aws s3 ls "s3://${BACKUP_S3_BUCKET%/}/pondiq/postgres/" --recursive --region "$AWS_REGION" "${AWS_ENDPOINT_ARGS[@]}" | awk '$4 ~ /\.dump\.age$/ {print $4}' | sort | tail -1)"
if [[ -z "$latest" ]]; then echo 'No encrypted PondIQ backup found' >&2; exit 1; fi
aws s3 cp "s3://${BACKUP_S3_BUCKET%/}/${latest}" "$workdir/backup.dump.age" --region "$AWS_REGION" "${AWS_ENDPOINT_ARGS[@]}" --only-show-errors
aws s3 cp "s3://${BACKUP_S3_BUCKET%/}/${latest}.sha256" "$workdir/backup.dump.age.sha256" --region "$AWS_REGION" "${AWS_ENDPOINT_ARGS[@]}" --only-show-errors
expected="$(cat "$workdir/backup.dump.age.sha256")"
printf '%s  backup.dump.age\n' "$expected" | (cd "$workdir" && sha256sum --check -)
age --decrypt --identity "$BACKUP_AGE_IDENTITY_FILE" --output "$workdir/backup.dump" "$workdir/backup.dump.age"
pg_restore --list "$workdir/backup.dump" > "$workdir/manifest.txt"
test -s "$workdir/manifest.txt"
db="pondiq_restore_$(date -u +%s)_$$"
createdb --maintenance-db=postgres "$db"
cleanup_db() { dropdb --if-exists --maintenance-db=postgres "$db" >/dev/null 2>&1 || true; }
trap 'cleanup_db; rm -rf "$workdir"' EXIT
pg_restore --exit-on-error --no-owner --no-acl --dbname="$db" "$workdir/backup.dump"
psql --dbname="$db" --set=ON_ERROR_STOP=1 --tuples-only --no-align -c "SELECT CASE WHEN to_regclass('public.farms') IS NOT NULL AND to_regclass('public.users') IS NOT NULL AND to_regclass('public.schema_migrations') IS NOT NULL THEN 'restore-schema-ok' ELSE 'restore-schema-missing' END" | grep -qx 'restore-schema-ok'
farm_count="$(psql --dbname="$db" --set=ON_ERROR_STOP=1 --tuples-only --no-align -c 'SELECT COUNT(*) FROM farms')"
user_count="$(psql --dbname="$db" --set=ON_ERROR_STOP=1 --tuples-only --no-align -c 'SELECT COUNT(*) FROM users')"
if [[ "$farm_count" -lt 1 || "$user_count" -lt 1 ]]; then
  echo "Restored database is missing expected farm/user records (farms=$farm_count users=$user_count)" >&2
  exit 1
fi
printf 'Restored database contents: farms=%s users=%s\n' "$farm_count" "$user_count"
printf 'Encrypted backup restored and schema-checked successfully: %s\n' "$latest"
