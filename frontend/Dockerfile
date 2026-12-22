# syntax=docker/dockerfile:1.7

# ---- build: compile the static site ----
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# ---- runtime: unprivileged nginx serving static files ----
FROM nginxinc/nginx-unprivileged:1.29-alpine AS runtime
# Apply Alpine security fixes that are newer than the base image (the release scan blocks CRITICALs).
USER root
RUN apk upgrade --no-cache
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
USER 101
EXPOSE 8080
