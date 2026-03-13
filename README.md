# Multi-Tenant RAG Application

A production-ready, **session-isolated Retrieval-Augmented Generation (RAG)** platform built on Azure. Users upload their own documents and chat with an AI that answers questions using **only their own files**, scoped to the current conversation session.

---

## Features

- **Per-user data isolation** — every AI Search query is hard-filtered by `user_id`; blob paths are prefixed with `{user_id}/`
- **Per-session context isolation** — each chat session gets a unique `session_id`; documents uploaded in one session are invisible to other sessions
- **Strict RAG-only responses** — the AI agent refuses general-knowledge questions and only answers from uploaded documents
- **Multi-tenant agent pool** — SHA-256 hash assigns each user to a dedicated Foundry Agent v2 instance (scales to thousands of users)
- **Zero-secret architecture** — Azure Managed Identity + Key Vault; no passwords or API keys in code
- **Async throughout** — Quart + `redis.asyncio` + `azure.cosmos.aio` for high concurrency
- **One-command Azure deployment** with Azure Developer CLI (`azd`)

---

## Architecture

```
┌─────────────────────┐        HTTPS        ┌──────────────────────────────┐
│   React 18 + Vite   │ ──────────────────> │   Quart (async Python 3.11)  │
│   TypeScript 5.5    │                     │                              │
│   Tailwind CSS      │                     │  ┌─────────────────────────┐ │
│   Redux Toolkit     │ <── JSON/REST ───── │  │     Upload pipeline     │ │
└─────────────────────┘                     │  │  File → Extract → Chunk │ │
                                            │  │  → Tag session_id       │ │
                                            │  │  → Index to AI Search   │ │
                                            │  └─────────────────────────┘ │
                                            │                              │
                                            │  ┌─────────────────────────┐ │
                                            │  │      Chat pipeline      │ │
                                            │  │  session_id filter      │ │
                                            │  │  → AI Search (OData)    │ │
                                            │  │  → Foundry Agent v2     │ │
                                            │  │  → Cited response       │ │
                                            │  └─────────────────────────┘ │
                                            └──────────────┬───────────────┘
                                                           │
                 ┌──────────────┬─────────────┬───────────┼────────────────┐
                 │              │             │           │                │
          Azure Blob      AI Search      Cosmos DB     Redis         AI Foundry
          (documents)    (vector idx)  (chat threads) (session IDs)  (Agent v2)
```

---

## Tech Stack

| Layer | Technologies |
|-------|-------------|
| **Frontend** | React 18, TypeScript 5.5, Vite 6, Tailwind CSS 3.4, Redux Toolkit 2.2 |
| **Backend** | Python 3.11, Quart (async), pydantic-settings v2, redis.asyncio |
| **AI** | Azure AI Foundry Agent v2, Azure AI Search (vector + keyword) |
| **Storage** | Azure Blob Storage, Azure Cosmos DB (chat threads), Azure Cache for Redis |
| **Auth** | Microsoft Entra ID (JWKS RS256) in production; `dev-<userId>` tokens in dev mode |
| **Infrastructure** | Azure Container Apps, Azure Static Web Apps, Bicep, Managed Identity |
| **Deployment** | Azure Developer CLI (`azd`), Docker |

---

## Key Design Decisions

| Concern | Approach |
|---------|----------|
| **User isolation** | Every AI Search query enforces `user_id eq '<id>'` OData filter; blobs stored under `{user_id}/` prefix |
| **Session isolation** | Each chat session has a UUID `session_id` stored in Redis/Cosmos DB; documents tagged at upload time and filtered at query time |
| **Agent scaling** | SHA-256 hash deterministically assigns each user to an agent pool slot (1 agent per 1,000 users by default) |
| **Concurrency** | Redis distributed locks (SET NX + Lua compare-and-delete) guard concurrent index writes per user |
| **Secrets** | Zero secrets in code — Azure Managed Identity for all Azure SDK calls; Key Vault for any remaining config |
| **Thread storage** | Pluggable: Redis (fast, ephemeral) or Cosmos DB (durable); configured via `THREAD_STORE_BACKEND` |
| **Infrastructure** | Bicep modules with least-privilege RBAC role assignments per resource |

---

## Prerequisites

- [Python 3.11+](https://www.python.org/downloads/)
- [Node.js 20+](https://nodejs.org/)
- [Docker](https://www.docker.com/products/docker-desktop/) (for local Redis)
- [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli) (`az`)
- [Azure Developer CLI](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/install-azd) (`azd`) — for cloud deployment

---

## Quick Start (Local Development)

### 1. Clone and configure

```bash
git clone https://github.com/<your-org>/multi-tenant-rag-app.git
cd multi-tenant-rag-app

cp .env.example backend/.env
# Edit backend/.env — fill in your Azure resource URLs
```

### 2. Start everything

Using the helper script (starts Redis + Backend + Frontend):

```bash
bash scripts/run_dev.sh
```

Or manually in three terminals:

```bash
# Terminal 1 — Redis (local)
docker run -d --name rag-redis -p 6379:6379 redis:7-alpine

# Terminal 2 — Backend (port 8000)
cd backend
pip install -r requirements.txt
export PYTHONPATH=$PWD           # Linux/macOS
# $env:PYTHONPATH = "$PWD"      # Windows PowerShell
python -m app.main

# Terminal 3 — Frontend (port 5173)
cd frontend
npm install
npm run dev
```

### 3. Create the Azure AI Search index

Run once before uploading documents (or after schema changes):

```bash
AZURE_SEARCH_ENDPOINT=https://<your-service>.search.windows.net \
  python scripts/create_search_index.py
```

### 4. Try it out

Open `http://localhost:5173`. In **dev mode**, authentication uses simple bearer tokens.
Upload a document, then ask questions about it in the chat. Because `DEV_AUTH_ENABLED=true`
by default, the backend accepts `Bearer dev-<any-username>` as a valid token.

---

## Environment Variables

Copy `.env.example` to `backend/.env` and fill in the values. **Never commit `.env`** — it is in `.gitignore`.

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `AZURE_STORAGE_ACCOUNT_URL` | Yes | — | `https://<account>.blob.core.windows.net` |
| `AZURE_STORAGE_CONTAINER_NAME` | — | `user-documents` | Blob container name |
| `AZURE_SEARCH_ENDPOINT` | Yes | — | `https://<service>.search.windows.net` |
| `AZURE_SEARCH_INDEX_NAME` | — | `rag-documents` | Search index name |
| `AZURE_SEARCH_CONNECTION_ID` | Yes | — | Full ARM resource ID of the AI Search connection in the Foundry project |
| `AZURE_FOUNDRY_ENDPOINT` | Yes | — | Microsoft AI Foundry project endpoint |
| `AZURE_FOUNDRY_MODEL_DEPLOYMENT` | — | `gpt-4o` | Model deployment name inside Foundry |
| `REDIS_URL` | — | `redis://localhost:6379/0` | Redis connection URL |
| `THREAD_STORE_BACKEND` | — | `redis` | `redis` or `cosmosdb` |
| `COSMOS_DB_ENDPOINT` | Conditional | — | Required when `THREAD_STORE_BACKEND=cosmosdb` |
| `COSMOS_DB_DATABASE_NAME` | — | `rag-threads` | Cosmos DB database |
| `COSMOS_DB_CONTAINER_NAME` | — | `sessions` | Cosmos DB container |
| `ENTRA_TENANT_ID` | Prod only | — | Required for production JWT validation |
| `ENTRA_CLIENT_ID` | Prod only | — | Required for production JWT validation |
| `APP_ENV` | — | `development` | `development` or `production` |
| `DEV_AUTH_ENABLED` | — | `true` | Set `false` in production to require real Entra ID tokens |
| `ALLOWED_ORIGINS` | — | `*` | CORS origins, comma-separated |
| `LOG_LEVEL` | — | `INFO` | Python logging level |

---

## Docker Compose

Run the full stack locally with Docker:

```bash
docker compose up --build
```

Services:

- **backend** → `http://localhost:8000`
- **frontend** → `http://localhost:5173`
- **redis** → `localhost:6379`

---

## Deploy to Azure

This project uses **Azure Developer CLI (`azd`)** for one-command provisioning and deployment.

### First-time setup

```bash
# Authenticate to Azure
azd auth login

# Provision all infrastructure + deploy both services (~10-15 minutes)
azd up
```

`azd up` will:

1. Create a resource group with all required Azure resources (Container Apps, Static Web App, AI Search, Blob Storage, Redis Cache, Cosmos DB, AI Foundry, Key Vault, Container Registry, Managed Identity)
2. Build and push the backend Docker image to Azure Container Registry
3. Build and deploy the frontend to Azure Static Web Apps
4. Run post-provision hooks to connect AI Search to the Foundry project

### Redeploy code changes (no infra changes)

```bash
azd deploy          # redeploy both services
azd deploy backend  # backend only
azd deploy frontend # frontend only
```

### Tear down all resources

```bash
azd down
```

### Manual Bicep deployment (alternative to azd)

```bash
az deployment group create \
  --resource-group <your-rg> \
  --template-file infra/main.bicep \
  --parameters infra/parameters/dev.bicepparam
```

---

## Running Tests

```bash
cd backend
pip install -r requirements.txt
pytest --tb=short -q   # quick run
pytest -v              # verbose
```

---

## Utility Scripts

| Script | Purpose |
|--------|---------|
| `scripts/create_search_index.py` | Create or update the Azure AI Search index schema |
| `scripts/seed_agent_pool.py` | Pre-warm the Foundry agent pool |
| `scripts/full_cleanup.py` | Delete all blobs, search documents, Redis keys, Cosmos DB sessions — **dev/test only** |
| `scripts/run_dev.sh` | Start Redis, backend, and frontend in one command |

---

## Project Structure

```
.
├── azure.yaml                         # Azure Developer CLI project definition
├── docker-compose.yml
├── .env.example                       # Template — copy to backend/.env
├── .gitignore
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py                    # Quart app factory, startup/shutdown lifecycle
│       ├── config.py                  # pydantic-settings configuration
│       ├── agents/
│       │   ├── agent_pool_manager.py  # Hash-based pool, scales to N x 1000 users
│       │   ├── agent_v2_client.py     # Foundry Agent v2 run + OData filter injection
│       │   ├── agent_definition.py
│       │   └── foundry_client.py
│       ├── auth/
│       │   ├── token_validator.py     # Entra ID JWKS RS256 validation
│       │   ├── decorators.py          # @token_required decorator
│       │   └── user_context.py
│       ├── concurrency/
│       │   ├── distributed_lock.py    # Redis SET NX + Lua CAS distributed lock
│       │   └── index_write_guard.py
│       ├── middleware/
│       │   ├── tenant_isolation_middleware.py
│       │   ├── logging_middleware.py
│       │   └── request_id_middleware.py
│       ├── models/
│       │   ├── chunk.py               # Includes session_id field
│       │   ├── document.py
│       │   └── chat_message.py
│       ├── routes/
│       │   ├── upload_routes.py       # POST /api/upload — tags chunks with session_id
│       │   ├── chat_routes.py         # POST /api/chat — session-scoped search
│       │   ├── document_routes.py     # GET / DELETE /api/documents
│       │   ├── health_routes.py
│       │   └── settings_routes.py
│       └── services/
│           ├── blob_storage_service.py
│           ├── chat_service.py        # Looks up session_id, delegates to agent
│           ├── chunking_service.py    # Stamps each chunk with session_id
│           ├── search_indexing_service.py   # Indexes session_id as filterable field
│           ├── document_extraction_service.py
│           └── thread_store.py        # Pluggable Redis / Cosmos DB session_id store
│
├── frontend/
│   └── src/
│       ├── api/          # Typed API clients (chat, upload, documents)
│       ├── auth/         # AuthProvider, ProtectedRoute
│       ├── components/   # Chat, upload, layout, common UI
│       ├── hooks/        # useChat, useUpload, useDocuments
│       ├── pages/        # Chat, Documents, Upload, Login
│       ├── store/        # Redux Toolkit slices
│       └── types/        # TypeScript interfaces
│
├── infra/
│   ├── main.bicep             # Bicep orchestrator
│   ├── modules/               # One module per Azure resource type
│   │   ├── container-app.bicep
│   │   ├── static-web-app.bicep
│   │   ├── ai-search.bicep
│   │   ├── storage-account.bicep
│   │   ├── redis-cache.bicep
│   │   ├── cosmos-db.bicep
│   │   ├── ai-foundry.bicep
│   │   ├── keyvault.bicep
│   │   └── managed-identity.bicep
│   ├── parameters/
│   │   ├── dev.bicepparam
│   │   └── prod.bicepparam
│   └── hooks/
│       ├── postprovision.ps1 / .sh
│       └── predeploy.ps1 / .sh
│
└── scripts/
    ├── create_search_index.py
    ├── seed_agent_pool.py
    ├── full_cleanup.py
    └── run_dev.sh
```

---

## API Reference

All endpoints (except `/health`) require `Authorization: Bearer <token>`.

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Basic health check |
| `GET` | `/health/pool` | Agent pool diagnostics |
| `POST` | `/api/upload` | Upload a document (`multipart/form-data`, field: `file`) |
| `POST` | `/api/chat` | Send a message `{ "message": "..." }` — session-scoped |
| `POST` | `/api/chat/new` | Start a new session (resets `session_id`, clears history) |
| `GET` | `/api/documents` | List documents uploaded by the authenticated user |
| `DELETE` | `/api/documents/{filename}` | Delete a document and its search index entries |

---

## Security Notes

- **Never commit** `backend/.env` or `.azure/` — both are excluded by `.gitignore`
- Set `DEV_AUTH_ENABLED=false` in production and configure Entra ID JWT validation
- The backend uses `DefaultAzureCredential` for all Azure SDK calls — no connection strings or access keys in code
- All inter-service permissions are Bicep-defined RBAC role assignments
- OData filter values are validated server-side to prevent filter injection attacks

---

## Contributing

1. Fork the repo and create a feature branch: `git checkout -b feature/my-feature`
2. Run the test suite: `cd backend && pytest -v`
3. Check for hardcoded secrets: `grep -rn "AccountKey\|password\|api_key\|secret" backend/app/`
4. Open a pull request with a clear description of the change

---

## License

MIT
