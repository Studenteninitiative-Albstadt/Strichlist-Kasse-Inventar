# Multi-stage frontend image.
#   target: dev   -> Vite dev server with HMR (used by docker-compose.override.yml)
#   target: build -> produces /app/dist static assets (served by nginx in prod)

FROM node:22-bookworm-slim AS deps
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install

# --- Development -------------------------------------------------------------
FROM node:22-bookworm-slim AS dev
WORKDIR /app
ENV NODE_ENV=development
COPY --from=deps /app/node_modules ./node_modules
COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]

# --- Production build --------------------------------------------------------
FROM deps AS build
WORKDIR /app
ENV NODE_ENV=production
COPY . .
RUN npm run build
# The resulting /app/dist is shared with nginx via a named volume in prod.
