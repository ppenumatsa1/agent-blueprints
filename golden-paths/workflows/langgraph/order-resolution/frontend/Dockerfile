FROM node:22-bookworm-slim AS build

WORKDIR /app
ARG NPM_REGISTRY=https://registry.npmjs.org/
COPY package.json package-lock.json ./
COPY frontend/package.json frontend/
RUN npm config set registry "$NPM_REGISTRY" \
    && npm ci --no-audit --no-fund

ARG VITE_ENTRA_TENANT_ID
ARG VITE_ENTRA_SPA_CLIENT_ID
ARG VITE_ENTRA_API_APP_ID_URI
COPY frontend/ frontend/
COPY verification/check-csp.mjs verification/
RUN npm run build --workspace frontend && npm run check-csp --workspace frontend

FROM nginxinc/nginx-unprivileged:alpine
USER root
RUN apk add --no-cache ca-certificates && test -r /etc/ssl/certs/ca-certificates.crt
USER 101
ENV API_UPSTREAM_SCHEME=http \
    API_UPSTREAM_HOST=api:8000 \
    NGINX_ENVSUBST_FILTER='^API_UPSTREAM_(SCHEME|HOST)$'
COPY frontend/nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/frontend/dist/ /usr/share/nginx/html/
EXPOSE 8080
