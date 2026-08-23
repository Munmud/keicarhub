# Creates the keicarhub single-table skeleton in DynamoDB Local.
# Schema mirrors infra/template.yaml `MainTable`; full single-table design lands in Section B (Steps 13-15).
# Idempotent: skips creation if the table already exists.
# NOTE: keep this file ASCII-only (no em dashes) - Windows PowerShell 5.1 reads BOM-less files as ANSI.
# Native aws calls are wrapped in `cmd /c ... 2>&1` so PS 5.1 never turns CLI stderr into a
# terminating NativeCommandError under EAP=Stop (it does even when captured/redirected).
#
# DynamoDB Local with -sharedDb namespaces data by (region + credentials). The dummy identity below
# MUST match the one used by scripts/start-local-api.ps1 (the sam local Lambda containers), or the
# functions will see an "empty" database even though list-tables shows the table from this shell.
$ErrorActionPreference = 'Stop'
$TableName = 'keicarhub-local-main'
$Endpoint = 'http://localhost:8000'
$Region = 'ap-northeast-1'

$env:AWS_ACCESS_KEY_ID = 'local'
$env:AWS_SECRET_ACCESS_KEY = 'local'
$env:AWS_REGION = $Region

$null = cmd /c "aws dynamodb describe-table --endpoint-url $Endpoint --region $Region --table-name $TableName 2>&1"
if ($LASTEXITCODE -eq 0) {
    Write-Host "Table '$TableName' already exists - nothing to do."
    exit 0
}

$null = cmd /c "aws dynamodb create-table --endpoint-url $Endpoint --region $Region --table-name $TableName --attribute-definitions AttributeName=pk,AttributeType=S AttributeName=sk,AttributeType=S --key-schema AttributeName=pk,KeyType=HASH AttributeName=sk,KeyType=RANGE --billing-mode PAY_PER_REQUEST 2>&1"
if ($LASTEXITCODE -ne 0) { throw "Failed to create table '$TableName'. Is DynamoDB Local running? (docker compose up -d)" }

cmd /c "aws dynamodb describe-table --endpoint-url $Endpoint --region $Region --table-name $TableName --query Table.TableStatus --output text 2>&1" | Write-Host
Write-Host "Table '$TableName' ready."


