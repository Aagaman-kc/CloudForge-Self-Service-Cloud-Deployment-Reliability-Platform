# syntax=docker/dockerfile:1.7

# ---------- Builder: install deps into /install ----------
FROM python:3.12-slim AS builder

WORKDIR /src
COPY pyproject.toml ./
COPY app ./app

# --mount=type=cache keeps downloaded wheels across builds.
# First build: 1-2 minutes. Every rebuild after: ~10 seconds.
# --index-url points at TUNA (Tsinghua) mirror — much faster from Asia.
RUN --mount=type=cache,target=/root/.cache/pip,sharing=locked \
    pip install \
    --default-timeout=120 \
    --retries=10 \
    --index-url https://pypi.tuna.tsinghua.edu.cn/simple \
    --prefix=/install \
    .

# ---------- Runtime: slim, non-root ----------
FROM python:3.12-slim AS runtime

RUN groupadd --system app && useradd --system --gid app --create-home app

WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=app:app app ./app

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]