# Image for the Surely MCP server only. The agent is published with `aetherion publish`.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    MCP_HTTP_HOST=0.0.0.0 \
    MCP_HTTP_PORT=8900

WORKDIR /app

COPY mcp_server/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY mcp_server ./mcp_server

RUN useradd --system --no-create-home app
USER app

EXPOSE 8900
CMD ["python", "-m", "mcp_server.server"]
