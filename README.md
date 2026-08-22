# keicarhub.com

Kei-car marketplace for Japan — React SPA + serverless AWS backend (HTTP API → Lambda → DynamoDB + S3), Cognito auth, Komoju payments.

**Status:** Phase 1 — 100% local demo, $0 AWS spend. The plan of record is [`todo.md`](todo.md); working conventions are in [`AGENTS.md`](AGENTS.md).

## Quickstart (local)

```powershell
# 1. Prerequisites: Node LTS, AWS CLI, SAM CLI, Docker Desktop (running)
docker compose up -d                      # DynamoDB Local :8000, LocalStack (S3) :4566
powershell scripts/create-local-table.ps1 # local DynamoDB table (matches infra/template.yaml)

# 2. Backend
cd backend; npm install; npm test         # Jest unit tests
cd ../infra; sam build; sam local start-api  # API on http://localhost:3000

# 3. Frontend (new terminal)
cd frontend; npm install; npm run dev     # http://localhost:5173

# 4. Verify the full loop (Step 12)
node scripts/verify-local-loop.mjs
```
