# ---- Production Stage ----
FROM python:3.11-slim AS production

WORKDIR /app

# Install trusted root certificates for SSL/TLS validation
RUN apt-get update && apt-get install -y ca-certificates && rm -rf /var/lib/apt/lists/*

# Copy only the dependency file first to leverage Docker layer caching.
COPY pyproject.toml ./

# Install production dependencies using pip.
# --no-cache-dir reduces image size by not storing pip's cache.
# The layer itself will still be cached by Docker if pyproject.toml doesn't change.
RUN pip install --no-cache-dir .

# Now copy the rest of the application code.
COPY src/ ./src/

# Run the application
CMD ["python", "src/main.py"]


# ---- Development Stage ----
FROM python:3.11 AS development

WORKDIR /app

# Install trusted root certificates for SSL/TLS validation
RUN apt-get update && apt-get install -y ca-certificates && rm -rf /var/lib/apt/lists/*

# Copy only the dependency file first to leverage Docker layer caching.
COPY pyproject.toml ./

# Install all dependencies (including dev) using pip.
RUN pip install --no-cache-dir ".[dev]"

# Now copy the rest of the application code.
COPY src/ ./src/

# The makefile will provide the command to run, so a simple CMD is fine.
CMD ["python"]
