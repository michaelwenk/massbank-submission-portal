FROM python:3.12-slim

# git: pushes to the contributor's fork; Java: MassBank Validator.jar + SPLASH helper
RUN apt-get update \
 && apt-get install -y --no-install-recommends git default-jre-headless \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# runtime/ holds uploads, git clones and the tools (validator, splash helper).
# The tools are not in the repo; docker-compose mounts them into /app/runtime/tools.
ENV RUNTIME_DIR=/app/runtime
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:application --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
