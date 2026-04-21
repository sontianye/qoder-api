FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]"

# Copy source
COPY qoder_api/ ./qoder_api/

# Expose port
EXPOSE 8000

# Run
CMD ["python", "-m", "qoder_api.main"]
