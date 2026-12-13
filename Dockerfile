FROM node:22-bookworm-slim@sha256:d20a7b8b4184bf74fe77499b5460a3d69e582bc733d50287e40c3fe791764851 AS frontend
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY vite.config.ts tsconfig.json ./
COPY frontend ./frontend
COPY scripts/validate-midi.ts ./scripts/validate-midi.ts
RUN npm run build

FROM python:3.12-slim-bookworm@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d AS runtime
ENV PIANO_PROFILE=server-local PIANO_SERVER_PORT=8765 \
    PIANO_STUDIO_DATA=/var/lib/piano-studio PIANO_AI_HOME=/opt/piano-runtime \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY vendor/requirements-linux-cp312-amd64.lock vendor/requirements-auth-linux.lock ./vendor/
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r vendor/requirements-linux-cp312-amd64.lock -r vendor/requirements-auth-linux.lock \
    && python -m pip check
COPY models/basic-pitch ./models/basic-pitch
COPY scripts/server_model.py ./scripts/server_model.py
RUN python scripts/server_model.py /opt/piano-runtime/.ai-runtime \
    && python -c 'import argon2, numpy, scipy, soundfile, soxr, quickjs, onnxruntime; assert "CPUExecutionProvider" in onnxruntime.get_available_providers()' \
    && groupadd --gid 10001 studio && useradd --uid 10001 --gid 10001 --no-create-home studio \
    && install -d -m 0700 -o 10001 -g 10001 /var/lib/piano-studio \
    && install -m 0600 -o 10001 -g 10001 /dev/null /var/lib/piano-studio/.volume-initialized \
    && install -d -m 0700 -o 10001 -g 10001 /var/lib/piano-studio/.proxy \
    && install -m 0600 -o 10001 -g 10001 /dev/null /var/lib/piano-studio/.proxy/.volume-initialized \
    && touch /app/.container
COPY backend ./backend
COPY ai/worker.py ai/linux_worker.py ai/note_creation.py ai/piano_post.py ./ai/
COPY --from=frontend /build/backend/studio/generated/validate-midi.js ./backend/studio/generated/
COPY --from=frontend /build/dist ./dist
USER 10001:10001
EXPOSE 8765
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=20s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-m", "backend.studio.server", "status"]
CMD ["python", "-m", "backend.studio.server", "serve"]
