FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt

WORKDIR /app
ARG PYTHON_PACKAGE_INDEX=https://pypi.org/simple
COPY backend/pyproject.toml backend/uv.lock backend/.python-version backend/agent-framework-core.sha256 ./
COPY verification/verify_framework_supply_chain.py verification/
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && test -r /etc/ssl/certs/ca-certificates.crt \
    && rm -rf /var/lib/apt/lists/* \
    && printf '%s\n' 'pip==26.2 --hash=sha256:931c303696af6fa3417112103b1cad26890e5a07eccb5b99783700e33f2b8aad' > pip-bootstrap.txt \
    && python -m pip install --no-cache-dir --require-hashes --no-deps --force-reinstall --only-binary=:all: --index-url "$PYTHON_PACKAGE_INDEX" -r pip-bootstrap.txt \
    && rm pip-bootstrap.txt \
    && python -m pip install --no-cache-dir --index-url "$PYTHON_PACKAGE_INDEX" uv==0.9.26 \
    && python verification/verify_framework_supply_chain.py \
        --index-url "$PYTHON_PACKAGE_INDEX" \
    && uv export --locked --no-dev --no-emit-project --no-header --no-annotate > /app/requirements-lock.txt \
    && uv pip install --system --no-cache --require-hashes --default-index "$PYTHON_PACKAGE_INDEX" -r /app/requirements-lock.txt \
    && python -m pip uninstall -y uv \
    && rm -f /app/requirements-lock.txt \
    && groupadd --system --gid 10001 blueprint \
    && useradd --system --uid 10001 --gid blueprint --no-create-home blueprint \
    && mkdir -p /var/lib/blueprint/checkpoints \
    && chown blueprint:blueprint /var/lib/blueprint/checkpoints \
    && chmod 700 /var/lib/blueprint/checkpoints

COPY --chown=blueprint:blueprint backend/app/ app/
COPY --chown=blueprint:blueprint hosted-agent/src/order_resolution_hosted/__init__.py \
    hosted-agent/src/order_resolution_hosted/bridge.py \
    hosted-agent/src/order_resolution_hosted/client.py \
    hosted-agent/src/order_resolution_hosted/credentials.py order_resolution_hosted/
COPY --chown=blueprint:blueprint business-service/src/business_service/ business_service/
COPY --chown=blueprint:blueprint backend/examples/ examples/
COPY --chown=blueprint:blueprint backend/migrations/ migrations/
USER blueprint

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
