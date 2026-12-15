# Public demo: the CA dashboard in offline mode (sample data, simulated portal and channel, no API keys).
FROM node:22-slim AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
RUN pip install --no-cache-dir uv==0.13.9
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev
COPY data/synthetic ./data/synthetic
COPY tests/fixtures/bills ./tests/fixtures/bills
COPY tests/fixtures/notices ./tests/fixtures/notices
COPY --from=web /app/frontend/dist ./frontend/dist
ENV PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "uv run --no-sync python -m gstagent.dashboard --lang ta-IN --host 0.0.0.0 --port ${PORT}"]
