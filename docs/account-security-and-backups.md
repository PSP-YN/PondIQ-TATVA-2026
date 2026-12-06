# PondIQ account security and encrypted backup operations

These controls are implemented in the repository. They are **not active on the hosted evaluation service until the required Render and GitHub secrets are configured** and the new deployment is live.

## Authenticator MFA

- Users sign in with username/password, then complete a five-minute TOTP challenge.
- TOTP secrets are encrypted at rest using Fernet. The stable `PONDIQ_MFA_ENCRYPTION_KEY` is mandatory for enrollment; without it setup fails closed.
- MFA setup requires the user's current password. An already-enabled factor cannot be silently replaced through the enrollment endpoint.
- Ten 128-bit one-use recovery codes are shown once at enrollment. Store them in a password manager or offline recovery vault. The database stores only SHA-256 hashes.
- MFA verification uses the shared Redis login limiter and a maximum of five attempts per challenge. TOTP time steps and recovery codes are consumed atomically to prevent replay across application instances. Password reset revokes existing sessions but deliberately does not remove MFA.
- Lost authenticator and lost recovery-code handling requires a separately verified support/admin recovery procedure; do not manually edit MFA rows in the production database.

Generate a Fernet key once and store it in Render as `PONDIQ_MFA_ENCRYPTION_KEY`:

```bash
python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Never rotate this key without a planned re-encryption migration and a verified backup. Losing it makes enrolled TOTP secrets unrecoverable.

## Verified email, invitations and password recovery

Configure these Render environment variables:

- `PONDIQ_PUBLIC_APP_URL=https://pondiq-tatva-2026.vercel.app`
- `PONDIQ_SMTP_HOST`, `PONDIQ_SMTP_PORT=587`, `PONDIQ_SMTP_USERNAME`, `PONDIQ_SMTP_PASSWORD`, `PONDIQ_SMTP_FROM`

Delivery uses SMTP STARTTLS with certificate verification. Plaintext SMTP is not supported. The production operations UI now provisions members through single-use 24-hour email invitations; the recipient chooses their own password. The old direct temporary-password provisioning endpoint is disabled in production. Existing accounts can add/change their email after current-password reauthentication; the new address is verified by a 60-minute link. Password reset is sent only to verified addresses, expires after 30 minutes, returns a non-enumerating response, and revokes every existing session after successful reset.

SMTP is not configured in the repository or deployment by default. Invitation sending returns an explicit service-unavailable error if SMTP is not configured; reset requests intentionally retain a generic response to avoid account enumeration.

## Encrypted PostgreSQL backup automation

The scheduled GitHub Actions workflow runs every six hours and can also be started manually. It performs:

1. `pg_dump` in PostgreSQL custom format from `PONDIQ_BACKUP_DATABASE_URL`.
2. Encryption with `age` using `PONDIQ_BACKUP_AGE_RECIPIENT` before any off-host upload.
3. SHA-256 checksum generation for the encrypted object.
4. Upload of ciphertext and checksum to the private S3 bucket under `pondiq/postgres/`.
5. Download of the latest encrypted object, checksum verification, decryption using the protected age identity, and a complete restore into a disposable PostgreSQL 16 service.
6. Required-schema checks after restore. The job fails if the backup cannot be decrypted or restored.

Generate an age identity on a trusted admin workstation:

```bash
age-keygen -o pondiq-backup-age-identity.txt
age-keygen -y pondiq-backup-age-identity.txt
```

Store the full private identity as GitHub Actions secret `PONDIQ_BACKUP_AGE_IDENTITY`; store the derived public recipient as `PONDIQ_BACKUP_AGE_RECIPIENT`. Keep a separate offline copy of the private identity. Loss of the identity means encrypted backups cannot be restored.

Create a **private** S3 bucket in the selected region with:

- S3 Block Public Access enabled at account and bucket level.
- Bucket versioning enabled.
- Default server-side encryption enabled (the workflow also requests SSE-S3).
- TLS-only bucket policy; do not permit `aws:SecureTransport=false`.
- Lifecycle policy from `infra/pondiq-backup-lifecycle.json` (35-day current-object expiry and incomplete multipart cleanup). If versioning is enabled, configure noncurrent-version expiry as well; the sample policy includes this.
- The least-privilege IAM policy in `infra/pondiq-backup-iam-policy.json`, with the bucket placeholder replaced. The automation identity needs only list access to the prefix and get/put access to objects in that prefix.

Add these GitHub Actions repository secrets:

| Secret | Value |
|---|---|
| `PONDIQ_BACKUP_DATABASE_URL` | Direct PostgreSQL connection string for the production database, with `sslmode=require` (or stronger); pooled Neon URLs are rejected |
| `PONDIQ_BACKUP_AGE_RECIPIENT` | Age public recipient |
| `PONDIQ_BACKUP_AGE_IDENTITY` | Full age private identity (secret) |
| `PONDIQ_BACKUP_S3_BUCKET` | Private bucket name only, no `s3://` prefix |
| `PONDIQ_BACKUP_AWS_REGION` | Bucket region |
| `PONDIQ_BACKUP_AWS_ACCESS_KEY_ID` | Dedicated IAM access key |
| `PONDIQ_BACKUP_AWS_SECRET_ACCESS_KEY` | Dedicated IAM secret key |

Do not put any of these values in `.env.example`, source control, workflow logs, or screenshots. Restrict who can edit workflows and read repository secrets. Prefer short-lived OIDC credentials if the storage account is later configured for GitHub OIDC.

Run **Actions → PondIQ encrypted PostgreSQL backups → Run workflow** after configuring all secrets. The release gate stays open until the workflow completes successfully and an operator confirms the restored test database and backup timestamp. Configure backup failure notifications in GitHub Actions; schedule success alone is not a retention or recovery guarantee.

## Restore procedure

The workflow automatically verifies a restore into a disposable PostgreSQL instance. For an operational restore, first provision a separate recovery database and review the selected backup timestamp. Download the ciphertext and checksum, verify the checksum, decrypt with the offline age identity, inspect with `pg_restore --list`, and restore into the isolated recovery database. Validate schema migrations, farm/user counts, membership ownership, readings and audit continuity before changing application connection strings. Never restore over the live production database as an untested first step.

The local PostgreSQL backup workflow is a release gate, not a claim that a live backup schedule is already active. It requires the secrets and external bucket configuration above.
