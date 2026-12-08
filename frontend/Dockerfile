# syntax=docker/dockerfile:1

# ---- build stage: Node + pnpm compile the app to static files -------------------------
FROM node:24-alpine AS build
WORKDIR /app
RUN corepack enable  # installs the pnpm version pinned in package.json "packageManager"
COPY package.json pnpm-lock.yaml ./
RUN --mount=type=cache,target=/root/.local/share/pnpm/store pnpm install --frozen-lockfile
COPY . .
RUN pnpm build

# ---- runtime stage: nginx serves dist/ and proxies /api; no Node in the final image ---
FROM nginxinc/nginx-unprivileged:1.29-alpine AS runtime
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD wget -q -O /dev/null http://127.0.0.1:8080/ || exit 1
