#!/usr/bin/env bash
set -euo pipefail

# Start Redis (if not already running via Docker)
if ! docker ps --format '{{.Names}}' | grep -q '^rag-redis$'; then
  echo "Starting Redis ..."
  docker run -d --name rag-redis -p 6379:6379 redis:7-alpine
fi

export REDIS_URL=redis://localhost:6379
export APP_ENV=development

# Backend
echo "Starting backend on :8000 ..."
(cd backend && pip install -q -r requirements.txt && python -m app.main) &
BACKEND_PID=$!

# Frontend
echo "Starting frontend on :5173 ..."
(cd frontend && npm install --silent && npm run dev) &
FRONTEND_PID=$!

trap 'kill $BACKEND_PID $FRONTEND_PID 2>/dev/null' EXIT
wait