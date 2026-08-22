# Creates the keicarhub single-table skeleton in DynamoDB Local.
# Schema mirrors infra/template.yaml `MainTable` — full single-table design lands in Section B (Steps 13-15).
# Idempotent: skips creation if the table already exists.
$ErrorActionPreference = 'Stop'
$TableName = 'keicarhub-local-main'
$Endpoint = 'http://localhost:8000'
$Region = 'ap-northeast-1'

aws dynamodb describe-table --endpoint-url $Endpoint --region $Region --table-name $TableName 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Host "Table '$TableName' already exists — nothing to do."
    exit 0
}

aws dynamodb create-table `
    --endpoint-url $Endpoint `
    --region $Region `
    --table-name $TableName `
    --attribute-definitions AttributeName=pk,AttributeType=S AttributeName=sk,AttributeType=S `
    --key-schema AttributeName=pk,KeyType=HASH AttributeName=sk,KeyType=RANGE `
    --billing-mode PAY_PER_REQUEST | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Failed to create table '$TableName'. Is DynamoDB Local running? (docker compose up -d)" }

aws dynamodb describe-table --endpoint-url $Endpoint --region $Region --table-name $TableName --query 'Table.[TableName,TableStatus]' --output text
Write-Host "Table '$TableName' ready."
