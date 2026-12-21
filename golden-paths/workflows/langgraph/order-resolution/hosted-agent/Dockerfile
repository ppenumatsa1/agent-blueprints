FROM python@sha256:6771159cd4fa5d9bba1258caf0b82e6b73458c694d178ad97c5e925c2d0e1a91

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONNOUSERSITE=1 \
    PYTHONPATH=/app/src \
    HOME=/home/hosted \
    AGENTSERVER_STATE_ROOT=/home/hosted/.agentserver \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt

WORKDIR /app
ARG PYTHON_PACKAGE_INDEX=https://pypi.org/simple
COPY requirements-linux.txt .
RUN python -c "import sys; from urllib.parse import urlsplit; u=urlsplit(sys.argv[1]); assert u.scheme == 'https' and u.hostname and not (u.username or u.password or u.query or u.fragment)" "$PYTHON_PACKAGE_INDEX" \
    && test -r /etc/ssl/certs/ca-certificates.crt \
    && printf '%s\n' 'pip==26.2 --hash=sha256:931c303696af6fa3417112103b1cad26890e5a07eccb5b99783700e33f2b8aad' > pip-bootstrap.txt \
    && python -m pip install --no-cache-dir --require-hashes --no-deps --force-reinstall --only-binary=:all: --index-url "$PYTHON_PACKAGE_INDEX" -r pip-bootstrap.txt \
    && rm pip-bootstrap.txt \
    && python -m pip install --no-cache-dir --require-hashes --only-binary=:all: --index-url "$PYTHON_PACKAGE_INDEX" -r requirements-linux.txt \
    && groupadd --system --gid 10001 hosted \
    && useradd --system --uid 10001 --gid hosted --create-home --home-dir /home/hosted hosted

COPY --chown=10001:10001 src/ src/
USER 10001:10001
EXPOSE 8088
CMD ["python", "-m", "order_resolution_langgraph"]
