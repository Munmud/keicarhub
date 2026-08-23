# Builds the SAM app then starts `sam local start-api` on :3000 with the dummy AWS identity
# required for DynamoDB Local. The build step is needed because functions/local-issuer has a
# requirements.txt (PyJWT); hello/health use the boto3 bundled in the AWS Python runtime.
# NOTE: keep this file ASCII-only (Windows PowerShell 5.1 reads BOM-less files as ANSI).
# NOTE: `sam build --use-container` pulls the python3.13 build image on the first run
# (one-time Docker cost; Docker Desktop must be running).
#
# DynamoDB Local with -sharedDb namespaces data by (region + credentials) - these env vars are
# inherited by the emulated Lambda containers and MUST match scripts/create-local-table.ps1.
$ErrorActionPreference = 'Stop'

$env:AWS_ACCESS_KEY_ID = 'local'
$env:AWS_SECRET_ACCESS_KEY = 'local'
$env:AWS_REGION = 'ap-northeast-1'

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $repoRoot 'infra')

sam build --use-container
if ($LASTEXITCODE -ne 0) { throw 'sam build failed - is Docker Desktop running?' }

# sam local picks up .aws-sam/build/template.yaml automatically once built.
sam local start-api --port 3000
