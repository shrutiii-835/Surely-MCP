# Surely Report Agent + MCP (AI-164 / AI-71 — Level 1)

NLP **select / filter / sort** over background-screening reports:
an **Aetherion agent** that calls an **MCP server**, which calls
the existing **reports-api** GraphQL. A user asks in plain English; the agent
parses it into a typed filter, the MCP tool runs the search (scoped to the user),
and the agent answers in plain words. Level 1 only — no counts/summaries/trends.

```
Aetherion agent (aetherion-sdk 0.0.144)          Surely MCP server (FastMCP, HTTP)
  sr_parse_query  (LLM: question → filter)
  sr_search_reports ──(agent_lib.mcp_lib)──►  tool: search_reports ──► reports-api GraphQL
  sr_explain      (LLM: results → answer)
```

The agent is an **MCP client** (`agent_lib.mcp_lib.HTTPClient`); the user's Bearer
token is forwarded over MCP to reports-api, which enforces persona scope.

Two independent axes (2×2) on the MCP server — `SURELY_PLATFORM` picks the
reports-api URL, `SURELY_PERSONA` picks the query:

| Platform | Persona | reports-api URL | query |
| --- | --- | --- | --- |
| `keystone` (IQSE requirement) | `CLIENT` | keystone | `reports` (orgUnit-scoped) |
| `keystone` | `INTERNAL_EMPLOYEE` | keystone | `internalReports` (unrestricted) |
| `tenant` | `CLIENT` | tenant | `reports` (orgUnit-scoped) |
| `tenant` | `INTERNAL_EMPLOYEE` | tenant | `internalReports` (unrestricted) |

Persona must match the token used. `CLIENT` tokens are scoped to their org units
(and permissions); `INTERNAL_EMPLOYEE` sees all. The persona does the scoping —
our filter only narrows within it.

## Layout

```
mcp_server/            # the MCP server (standalone, FastMCP, streamable HTTP)
  server.py            #   tool: search_reports
  reports_api.py       #   enums + typed filter + GraphQL client
  config.py            #   platform + persona + reports-api URL + token
  requirements.txt     #   dependencies for the hosted image
src/                   # the Aetherion agent
  agent/agent.py       #   @agent orchestrator: parse → search → explain
  tools/sr_parse_query.py   @tool  LLM: question → typed filter
  tools/sr_search_reports.py @tool  calls the MCP server
  tools/sr_explain.py        @tool  LLM: results → plain-language answer
  utils/mcp_client.py  #   connects to the MCP server, call_tool
  utils/llm.py         #   sanctioned gateway LLM (agent_lib)
  utils/enums.py       #   closed vocabularies for validation
  config.py            #   MCP_URL + token passthrough
bridge/server.py       # local /ask endpoint the UI chatbot calls (dev only)
tests/                 # unit tests
Dockerfile             # image for the MCP server only
```

## Security

- **No new data access, no DB.** The Bearer token is forwarded agent → MCP →
  reports-api, which applies the user's persona scope. Filters only *narrow*.
- **Typed, closed enums.** The model fills a schema; it never writes a query.
- **Minimal PII.** Only name + email are selected (no SSN/DOB).

## Run locally (VPN connected) — two processes

```bash
cp .env.example .env     # then fill in the values below
uv sync

# 1) the MCP server
uv run python -m mcp_server.server        # streamable HTTP on :8900

# 2) the agent's local endpoint for the UI chatbot
uv run python bridge/server.py            # POST http://localhost:8808/ask {question}
```

| Setting in `.env` | What to set |
| --- | --- |
| `SURELY_PLATFORM` | `keystone` or `tenant` |
| `KEYSTONE_REPORTS_API_URL` / `TENANT_REPORTS_API_URL` | The reports-api URL for that platform |
| `REPORTS_BEARER_TOKEN` | Your own login token, without the word `Bearer` |
| `SURELY_PERSONA` | The user type of that token. A mismatch returns `Forbidden` |
| `AI_GATEWAY_URL`, `BIFROST_VIRTUAL_KEY` | Optional. Without them the agent only does plain text search |

Both processes read `.env` at startup, so restart them after changing it.

The chatbot (in the `ui` repo) POSTs to `:8808/ask`; the agent runs
parse → MCP(search) → explain.

## Publish the agent (Aetherion)

Publishing ships `src/` and the root `.env`, so `.env` must not contain
`REPORTS_BEARER_TOKEN` or any keys. Set `MCP_URL` to the hosted MCP server. The
platform adds the AI gateway settings itself.

```bash
aetherion login --env sbox --tenant test
aetherion publish          # check the target before confirming
```

To publish again, raise `version` in `pyproject.toml` first: a version that is
already live is rejected.

## Host the MCP server

The MCP server is deployed separately, on a network that can reach reports-api:

```bash
docker build --platform linux/amd64 -t surely-mcp .
```

Set `SURELY_PLATFORM`, `SURELY_PERSONA` and the matching reports-api URL on the
container. Do not set `REPORTS_BEARER_TOKEN` there: requests without a user token
must fail.

## Tests

```bash
uv run pytest
```

## Not done yet (Level 1 open items)

- **MCP server hosting** — it must run where it can reach reports-api and where
  Aetherion can reach it. Until then, searches from the published agent fail.
- **User token on Aetherion** — the run form has an optional `bearer_token` field for
  testing. Remove it once the UI sends the signed-in user's token in the payload.
- **State / geography filter** — `ReportsFilter` has no state field. Defer or add.
- **Eval set** — question → expected filter, to measure NLP accuracy.
- **AI-128 / AI-33** — add sibling tools in `mcp_server/`; the agent reuses the
  same parse → MCP → explain flow.
