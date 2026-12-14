# Surely Report Agent (AI-164 / AI-71 — Level 1)

NLP **select / filter / sort** over background-screening reports. A user asks in
plain English; the **Surely agent** turns it into a typed filter; the **Surely
MCP server** runs it against the existing **reports-api** search, scoped to the
signed-in user. Level 1 only — no counts, summaries, or trends yet.

Ready for both platforms by one config switch:

| `SURELY_PLATFORM` | Persona | reports-api query |
| --- | --- | --- |
| `keystone` (client — the IQSE requirement) | client | `reports` |
| `tenant` (internal) | internal | `internalReports` |

## Layout

```
src/
  config.py              # platform + URLs + token source
  tools/search_reports.py# typed input (enums) + GraphQL client  (the MCP tool logic)
  mcp_server/server.py   # FastMCP server exposing search_reports  (stdio | http)
  agent/agent.py         # model + MCP tools + loop (the real agent)
  agent/llm.py           # LLM access (OpenAI tool-calling; swappable)
bridge/
  server.py              # local "dummy chatbot on client UI"
  static/index.html      # mock IQSE page + chat widget
```

## Security

- **No new data access.** The caller's Bearer token is forwarded unchanged;
  reports-api applies the user's persona scope. Filters only *narrow*.
- **Typed, closed enums.** The model fills a schema; it never writes a query and
  cannot invent a status or sort field.
- **Minimal PII.** Only name + email are selected (no SSN/DOB); results are trimmed.

## Run the local demo (VPN connected)

```bash
cp .env.example .env            # fill REPORTS_API_URL, REPORTS_BEARER_TOKEN, OPENAI_API_KEY
uv sync                         # or: pip install -e .
uv run python bridge/server.py  # open http://localhost:8808/
```

The bridge runs the agent in-process; the agent connects to the MCP server
in-memory (true MCP, one process) and calls reports-api over the VPN.

## Run the MCP server on its own (service mode)

```bash
MCP_TRANSPORT=http uv run python -m src.mcp_server.server   # Streamable HTTP on :8900
```

In HTTP mode the tool reads the Bearer token from each request's
`Authorization` header (production path).

## Not done yet (Level 1 open items)

- **State / geography filter** — `ReportsFilter` has no state field. Defer or add.
- **Eval set** — question → expected params, to measure NLP accuracy.
- **AI-128 (Criminal Monitoring)** — add a sibling tool under `src/tools/`; the
  core (server, auth, agent loop) is reused as-is.
