FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
ENV PYTHONPATH=/app/src
EXPOSE 8000
USER nobody
CMD ["/app/.venv/bin/uvicorn", "pcn_triage.api:app", "--host", "0.0.0.0", "--port", "8000"]
