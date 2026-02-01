# ----------------------------------------------
# Stage 1: Build React (Vite) assets
# ----------------------------------------------
FROM node:20-alpine AS build
WORKDIR /app

# Install deps separately to leverage Docker layer caching
COPY package.json package-lock.json* yarn.lock* pnpm-lock.yaml* ./
RUN npm install

# Copy the rest of the source
COPY . .

# Accept API base via build arg (optional override)
ARG VITE_API_BASE
ENV VITE_API_BASE=${VITE_API_BASE}

# Build production assets
# RUN cd app/platform_api/ui-src
# RUN npm install
RUN npm run build

# ----------------------------------------------
# Stage 2: Nginx for static serving
# ----------------------------------------------
FROM nginx:1.25-alpine AS runtime

# Copy custom nginx SPA config
COPY default.conf /etc/nginx/conf.d/default.conf

# Copy built assets
COPY --from=build /app/dist /usr/share/nginx/html

# Non-root best practice (optional) - nginx alpine already uses nginx user
EXPOSE 80

# Healthcheck (simple file existence)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s CMD [ -f /usr/share/nginx/html/index.html ] || exit 1

# Final image serves static UI
