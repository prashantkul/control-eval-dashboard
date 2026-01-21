FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY pyproject.toml ./
RUN pip install --no-cache-dir \
    "psycopg[binary,pool]>=3.1.0" \
    fastapi>=0.128.0 \
    polars>=1.37.1 \
    pydantic>=2.12.5 \
    pydantic-settings>=2.0.0 \
    python-dotenv>=1.0.0 \
    python-multipart>=0.0.21 \
    uvicorn>=0.40.0 \
    google-cloud-storage>=2.14.0 \
    google-cloud-pubsub>=2.19.0 \
    google-auth>=2.27.0 \
    anthropic>=0.40.0

# Copy source code
COPY src/ ./src/

# Install hatchling for build and then the package
RUN pip install --no-cache-dir hatchling && pip install --no-cache-dir .

EXPOSE 8080

# Set environment variables for Cloud Run
ENV PORT=8080

CMD ["python", "-m", "uvicorn", "control_dash.main:app", "--host", "0.0.0.0", "--port", "8080"]
