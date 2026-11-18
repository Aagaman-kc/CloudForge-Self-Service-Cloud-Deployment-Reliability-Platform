# syntax=docker/dockerfile:1.7

FROM python:3.12-slim AS builder
WORKDIR /src
COPY pyproject.toml ./
COPY main.py ./
RUN pip install --no-cache-dir --prefix=/install .

FROM python:3.12-slim AS runtime
RUN groupadd --system app && useradd --system --gid app --create-home app
WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=app:app main.py ./
USER app
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]