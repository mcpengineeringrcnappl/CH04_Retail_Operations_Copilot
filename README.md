# Retail Operations Copilot

Chapter 4 implementation from the MCP Engineering PRDs. The workbench demonstrates scoped inventory resources, supplier/catalogue capabilities, a bounded replenishment review, and human-approved retail actions.

> Synthetic retail sandbox only. Product, supplier, inventory, reserved quantities, costs and purchase-order drafts are fixtures. Approving a reorder creates a local sandbox draft; it does not contact a supplier or submit a real purchase order. Stock adjustments affect only this demo database. Do not enter real customer, supplier or confidential commercial data.

## Run with Docker Compose

Prerequisites: Docker Engine/Desktop with Compose v2 and network access for the initial image build. Create a private password once:

```bash
python3 -c 'import os,secrets; fd=os.open(".env", os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600); f=os.fdopen(fd,"w"); f.write("POSTGRES_PASSWORD="+secrets.token_urlsafe(32)+"\nRETAIL_SUBNET=10.253.47.0/24\n"); f.close()'
docker compose up --build -d
docker compose ps
```

Keep the ignored `.env` for later starts; the command refuses to overwrite an existing credentials file. PostgreSQL persists in the `retail-data` volume. The frontend and API bind to loopback and use ports distinct from Chapters 1–3.

| Surface | URL |
|---|---|
| Retail workbench | <http://localhost:5177> |
| API Explorer | <http://localhost:5177/api> |
| Knowledge Base | <http://localhost:5177/knowledge/about> |
| Swagger UI | <http://localhost:5177/docs> or <http://localhost:8004/docs> |
| OpenAPI JSON | <http://localhost:5177/openapi.json> |
| Backend readiness | <http://localhost:8004/api/v1/health> |

Demo identities are `demo-manager`, `demo-planner`, `demo-merchandiser` and `demo-admin`. These are public local fixtures, not production authentication. Never expose this stack outside loopback.

```bash
docker compose logs --tail=80 backend
docker compose stop       # keeps the database volume and .env
docker compose up -d      # resumes the same project
```

## Try the workflow

1. Select the Northline store workspace and a SKU.
2. Choose **Build replenishment review** and inspect on-hand/reserved/available counts, reorder threshold, target stock, supplier terms, provenance and MCP invocation trace.
3. Set an action quantity and reason, then choose **Preview reorder** or **Preview stock adjustment**.
4. Review the exact action snapshot, including estimated fixture cost and current stock. Reject to leave state unchanged, or approve to create a local sandbox order/adjustment.
5. Open **Orders & history** to inspect request, approval, effect and audit records.
6. Browse **MCP capabilities**, the API Explorer, Swagger and the seven-topic Knowledge Base.
7. Use **Check My Understanding** for seven questions per Knowledge Base topic.

## Implemented stack

| Technology | Role |
|---|---|
| Python 3.13, FastAPI, Pydantic | Typed backend, identity/workspace checks, REST and generated OpenAPI/Swagger |
| Official MCP Python SDK 2.3.0 | Negotiated stdio client/server sessions using protocol `2026-07-28` |
| LangChain 1.x | Read-only tool wrapper, provenance Documents and governed prompt formatting |
| LangGraph 1.x | Fixed inventory/supplier/replenishment read graph; no write tools in the graph |
| PostgreSQL 17, Psycopg 3 | SKU stock, requests, invocation trace, exact approval snapshots, local orders, adjustments and audit |
| OpenTelemetry SDK | Local HTTP/MCP spans, counters and latency histogram; external export is off |
| React 19, TypeScript, React Router, Vite, Lucide | Workbench, API Explorer, Knowledge Base and responsive approval flow |
| Pytest, Vitest/Testing Library, Playwright | Domain, database/API, real MCP protocol, UI and browser acceptance tests |
| Docker Compose, nginx | Isolated PostgreSQL, backend and React/static UI services |

Dependencies are pinned in [backend/requirements.lock](backend/requirements.lock) and [frontend/package-lock.json](frontend/package-lock.json). External LangSmith tracing is disabled; no external model is called.

## API and MCP contracts

The complete HTTP and MCP reference is in [docs/API.md](docs/API.md). FastAPI generates the shared contract used by the in-app API Explorer, Swagger and `/openapi.json`. The HTTP API is separate from the official MCP protocol session.

Read tools retrieve a workspace-scoped catalogue, stock, supplier terms and replenishment rule. `submit_reorder` and `stock_adjustment` are side-effecting sandbox tools: they accept only an approved action ID bound to its actor/workspace and exact preview. A reorder writes a local draft and never contacts the supplier.

## Tests

Backend tests, including actual SDK discovery/tool/resource/prompt calls and PostgreSQL transactions, run inside Compose:

```bash
docker compose exec -T backend python -m pytest -q -p no:cacheprovider
```

Frontend and browser checks:

```bash
cd frontend
npm ci
npm test
npm run build
npx playwright install chromium   # only if Playwright's browser is absent
npm run test:e2e
npm run screenshots              # requires the running Compose app
```

## Working screenshots

The [screenshot index](docs/screenshots/index.md) links 14 current desktop/mobile UI, approval, API and Swagger captures generated from the running Compose project with synthetic data.

- [Retail inventory dashboard](docs/screenshots/01-retail-dashboard.png)
- [Replenishment evidence](docs/screenshots/02-replenishment-review.png)
- [Exact action preview](docs/screenshots/03-action-preview.png)
- [MCP capabilities](docs/screenshots/04-mcp-capabilities.png)
- [About this Project](docs/screenshots/05-about-project.png)
- [Explain the Code](docs/screenshots/07-explain-the-code.png)
- [Tools & Frameworks](docs/screenshots/08-tools-and-frameworks.png)
- [Check My Understanding](docs/screenshots/10-check-understanding.png)
- [API Explorer](docs/screenshots/11-api-explorer.png)
- [Swagger UI](docs/screenshots/12-swagger.png)
- [Admin policy and telemetry](docs/screenshots/13-admin-observability.png)
- [Mobile dashboard](docs/screenshots/14-retail-mobile.png)

## Scope and limits

This folder implements the Chapter 4 Retail Operations Copilot PRD only. Chapters 1–3 have sibling implementations; Chapters 5–45 remain separate projects. Retail fixtures are not a demand-forecasting model or real supplier integration. Production identity, approval policy, data retention, supplier integrations, load/SLO validation and independent retail-domain review remain out of scope.
