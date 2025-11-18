# Stage 1: Builder stage
FROM python:3.11-slim as builder

WORKDIR /app

# Copy requirements.txt
COPY requirements.txt .

# Install dependencies
RUN pip install --user --no-warn-script-location \
    --prefer-binary \
    -r requirements.txt

# Stage 2: Runtime stage
FROM python:3.11-slim

WORKDIR /app

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    TZ=Asia/Yangon \
    PATH=/root/.local/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1

# Copy Python packages from builder
COPY --from=builder /root/.local /root/.local

# Create necessary directories
RUN mkdir -p /app/logs && chmod 755 /app/logs
RUN mkdir -p /app/templates/email && chmod 755 /app/templates

# Copy source code
COPY . /app

EXPOSE 8116

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8116/api/health')"

# Run application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8116"]