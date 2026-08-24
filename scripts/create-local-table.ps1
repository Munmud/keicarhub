# Creates the keicarhub single table in DynamoDB Local and the media bucket in LocalStack S3
# (keicarhub-local-media) - both matching infra/template.yaml. Table shape comes from the
# CANONICAL schema module (backend/layers/db/python/db/schema.py) - the same definition the
# template mirrors and pytest parity-tests (todo.md Steps 14/15/20; Step 29 for the bucket). Idempotent; recreates on schema drift.
# NOTE: keep this file ASCII-only (no em dashes) - Windows PowerShell 5.1 reads BOM-less files as ANSI.
# The backend venv python is wrapped in `cmd /c ... 2>&1` so PS 5.1 never turns CLI stderr
# into a terminating NativeCommandError under EAP=Stop.
#
# DynamoDB Local with -sharedDb namespaces data by (region + credentials). The dummy identity
# below MUST match the one used by scripts/start-local-api.ps1 (the sam local Lambda containers)
# and the identity pinned inside scripts/create-local-table.py, or functions will see an
# "empty" database even though list-tables shows the table from this shell.
$ErrorActionPreference = 'Stop'
# $PSScriptRoot is always absolute (unlike $MyInvocation...Path, which can stay relative
# when the script is invoked as `powershell -File scripts\create-local-table.ps1`).
$RepoRoot = Split-Path -Parent $PSScriptRoot

$env:AWS_ACCESS_KEY_ID = 'local'
$env:AWS_SECRET_ACCESS_KEY = 'local'
$env:AWS_REGION = 'ap-northeast-1'

$Py = Join-Path $RepoRoot 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $Py)) { throw "backend\.venv not found - create it first: cd backend; python -m venv .venv; .venv\Scripts\python.exe -m pip install -r requirements-dev.txt" }
cmd /c "`"$Py`" `"$RepoRoot\scripts\create-local-table.py`" 2>&1" | Write-Host
if ($LASTEXITCODE -ne 0) { throw "create-local-table.py failed - is DynamoDB Local running? (docker compose up -d)" }


