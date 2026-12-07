# Frontend image: Next.js application served with `next start`.
#
# Build and run on its own:
#   docker build -t event-frontend --build-arg NEXT_PUBLIC_API_URL=http://localhost:8000/api .
#   docker run -p 3000:3000 event-frontend
#
# Usually started through docker-compose.yml in the repository root instead.

# --- Stage 1: install dependencies exactly as pinned in package-lock.json ---
FROM node:22-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

# --- Stage 2: build the production bundle ---
FROM node:22-slim AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .

# NEXT_PUBLIC_* values are fixed into the browser bundle at build time, so the
# backend URL must be given here and not when the container starts.
ARG NEXT_PUBLIC_API_URL=http://localhost:8000/api
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL \
    NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# --- Stage 3: run the built app as a normal user ---
FROM node:22-slim AS runner
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1
COPY --from=builder --chown=node:node /app ./
USER node

EXPOSE 3000
CMD ["npm", "run", "start"]
