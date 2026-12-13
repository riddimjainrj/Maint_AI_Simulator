# Build the React app, then serve the static bundle behind a same-origin API proxy.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . ./
ARG VITE_SIMULATOR_PORT=8091
ENV VITE_SIMULATOR_PORT=${VITE_SIMULATOR_PORT}
ARG VITE_SIMULATOR_HOST=
ENV VITE_SIMULATOR_HOST=${VITE_SIMULATOR_HOST}
RUN npm run build

FROM nginx:alpine
ENV PORT=80 \
    BACKEND_HOST=backend:8000 \
    BACKEND_SCHEME=http \
    NGINX_ENVSUBST_FILTER=^(BACKEND_HOST|BACKEND_SCHEME|PORT)$
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD wget -q -O /dev/null http://localhost/ || exit 1
