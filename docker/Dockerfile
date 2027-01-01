FROM node:22-slim AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra postgresql-client && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY backend backend
COPY scripts scripts
COPY spec/modules.json spec/agents.json spec/
COPY sources/Cold-Case-Registre.xlsx sources/
COPY alembic.ini .
COPY --from=web /app/frontend/dist frontend/dist
RUN useradd -u 10001 coldcase && mkdir -p /donnees && chown coldcase /donnees
USER coldcase
ENV CC_DATA_DIR=/donnees CC_HOST=0.0.0.0
