# Starts `sam local start-api` on :3000 with the dummy AWS identity required for DynamoDB Local.
# DynamoDB Local with -sharedDb namespaces data by (region + credentials) - these env vars are
# inherited by the emulated Lambda containers and MUST match scripts/create-local-table.ps1.
# Keep this file ASCII-only (Windows PowerShell 5.1 reads BOM-less files as ANSI).
$ErrorActionPreference = 'Stop'

$env:AWS_ACCESS_KEY_ID = 'local'
$env:AWS_SECRET_ACCESS_KEY = 'local'
$env:AWS_REGION = 'ap-northeast-1'

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $repoRoot 'infra')
sam local start-api --port 3000
