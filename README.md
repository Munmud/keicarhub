# keicarhub.com

Kei-car marketplace for Japan — React SPA + serverless AWS backend (HTTP API → Lambda → DynamoDB + S3), Cognito auth, Komoju payments.

**Status:** Phase 1 — 100% local demo, $0 AWS spend. The plan of record is [`todo.md`](todo.md); working conventions are in [`AGENTS.md`](AGENTS.md).

## Quickstart (local)

```powershell
# 1. Prerequisites: Node LTS (frontend), Python 3.11+ (backend tooling), AWS CLI, SAM CLI, Docker Desktop (running)
docker compose up -d                      # DynamoDB Local :8000, LocalStack (S3) :4566
powershell scripts/create-local-table.ps1 # local DynamoDB table + LocalStack media bucket (matches infra/template.yaml)

# 2. Backend (Python — see docs/decisions/backend-python.md)
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest        # unit + db-layer tests (Docker must be up)
cd ..
powershell scripts/start-local-api.ps1    # sam build + sam local API on :3000

# 3. Frontend (new terminal)
cd frontend; npm install; npm run dev     # http://localhost:5173

# 4. Verify the full loop (Step 12)
backend\.venv\Scripts\python.exe scripts\verify-local-loop.py
# 5. Verify the auth flow: signup -> login -> protected /auth/me + denials (Step 26)
backend\.venv\Scripts\python.exe scripts\verify-auth-flow.py
# 6. API contract: docs/openapi.yaml (GENERATED from the handlers' pydantic models;
#    view at editor.swagger.io). Regenerate after any models/route change:
backend\.venv\Scripts\python.exe scripts\generate_openapi.py
```

Note: the local scripts pin a dummy AWS identity (`AWS_ACCESS_KEY_ID=local`, region `ap-northeast-1`).
DynamoDB Local with `-sharedDb` namespaces data by region + credentials, so the table script and the
sam local containers must agree — always use these two scripts instead of raw commands.
