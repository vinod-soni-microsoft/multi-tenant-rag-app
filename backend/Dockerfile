# ---- build stage ----
FROM python:3.11-slim AS builder

WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---- runtime stage ----
FROM python:3.11-slim

WORKDIR /app
COPY --from=builder /install /usr/local

COPY app ./app

EXPOSE 8000

# Hypercorn is bundled with Quart – use it as the ASGI server
CMD ["hypercorn", "app.main:app", "--bind", "0.0.0.0:8000"]