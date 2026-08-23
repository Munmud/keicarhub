# Creates the keicarhub single table in DynamoDB Local using the CANONICAL schema module
# (backend/layers/db/.../db/schema.js) - the same definition infra/template.yaml mirrors
# and Jest parity-tests (todo.md Steps 14/15/20). Idempotent; recreates on schema drift.
# NOTE: keep this file ASCII-only (no em dashes) - Windows PowerShell 5.1 reads BOM-less files as ANSI.
# Native node is wrapped in `cmd /c ... 2>&1` so PS 5.1 never turns CLI stderr into a
# terminating NativeCommandError under EAP=Stop.
#
# DynamoDB Local with -sharedDb namespaces data by (region + credentials). The dummy identity
# below MUST match the one used by scripts/start-local-api.ps1 (the sam local Lambda containers)
# and the identity pinned inside scripts/create-local-table.mjs, or functions will see an
# "empty" database even though list-tables shows the table from this shell.
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

$env:AWS_ACCESS_KEY_ID = 'local'
$env:AWS_SECRET_ACCESS_KEY = 'local'
$env:AWS_REGION = 'ap-northeast-1'

$Node = (Get-Command node).Source
cmd /c "`"$Node`" `"$RepoRoot\scripts\create-local-table.mjs`" 2>&1" | Write-Host
if ($LASTEXITCODE -ne 0) { throw "create-local-table.mjs failed - is DynamoDB Local running? (docker compose up -d)" }


