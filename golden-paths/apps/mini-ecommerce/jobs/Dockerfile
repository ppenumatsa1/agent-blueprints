ARG BACKEND_IMAGE
FROM ${BACKEND_IMAGE}

COPY --chown=10001:10001 fulfillment/ /app/fulfillment/

CMD ["python", "-m", "fulfillment"]
