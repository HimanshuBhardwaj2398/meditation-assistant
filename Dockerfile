FROM python:3.12-slim-bookworm AS build
WORKDIR /app
ENV POETRY_VIRTUALENVS_IN_PROJECT=true POETRY_NO_INTERACTION=1
RUN pip install --no-cache-dir poetry==2.5.1
COPY pyproject.toml poetry.lock ./
RUN poetry install --only main --no-root --no-ansi && \
    .venv/bin/python -c "import importlib.util as u; assert not any(u.find_spec(m) for m in ['torch','streamlit'])"

FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HOME=/tmp LITELLM_LOCAL_MODEL_COST_MAP=True
COPY --from=build /app/.venv .venv
COPY agent/ agent/
COPY api/ api/
COPY config/ config/
COPY core/ core/
COPY db/ db/
COPY observability/ observability/
COPY retrieval/ retrieval/
COPY suttamap/ suttamap/
COPY data/suttamap/*.yaml data/suttamap/titles.jsonl data/suttamap/
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s \
    CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/healthz',timeout=3)"
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--limit-concurrency", "48"]
