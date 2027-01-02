# Siraj Senses MCP server image (zero dependencies).
# The io.modelcontextprotocol.server.name label is how the
# official MCP Registry verifies OCI package ownership:
# it must exactly match "name" in server.json.
FROM python:3.12-slim

LABEL io.modelcontextprotocol.server.name="io.github.badrafinds/siraj-senses"
LABEL org.opencontainers.image.source="https://github.com/badrafinds/siraj-senses"
LABEL org.opencontainers.image.title="Siraj Senses"
LABEL org.opencontainers.image.description="Local-first eyes, ears, mouth and document senses for AI agents, with cross-modal fusion."
LABEL org.opencontainers.image.licenses="MIT"

WORKDIR /app
COPY src/ /app/src/
COPY LICENSE README.md /app/

ENV PYTHONPATH=/app/src \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN useradd --create-home --uid 10001 siraj
USER siraj

ENTRYPOINT ["python", "-m", "siraj_senses.cli"]
CMD ["mcp"]
