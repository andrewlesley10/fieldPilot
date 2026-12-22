FROM python:3.12-slim AS base
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_PYTHON_DOWNLOADS=never PATH="/app/.venv/bin:$PATH"
RUN python -m pip install --no-cache-dir uv==0.13.8 && useradd --create-home --uid 10001 dispatcher
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache && mkdir .local && chown dispatcher .local
COPY fieldpilot ./fieldpilot
USER dispatcher
EXPOSE 8750
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s CMD python -c "import socket; socket.create_connection(('127.0.0.1',8750),timeout=4).close()"
CMD ["uvicorn","fieldpilot.app:create_app","--factory","--host","0.0.0.0","--port","8750","--no-access-log","--no-proxy-headers"]
