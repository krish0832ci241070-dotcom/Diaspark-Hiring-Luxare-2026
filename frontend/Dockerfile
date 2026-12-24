FROM node:20-alpine AS build
WORKDIR /app

ARG VITE_API_BASE_URL
ARG VITE_FIREBASE_API_KEY
ARG VITE_FIREBASE_AUTH_DOMAIN
ARG VITE_FIREBASE_PROJECT_ID
ARG VITE_FIREBASE_STORAGE_BUCKET
ARG VITE_FIREBASE_MESSAGING_SENDER_ID
ARG VITE_FIREBASE_APP_ID
ARG VITE_FIREBASE_MEASUREMENT_ID

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_FIREBASE_API_KEY=$VITE_FIREBASE_API_KEY
ENV VITE_FIREBASE_AUTH_DOMAIN=$VITE_FIREBASE_AUTH_DOMAIN
ENV VITE_FIREBASE_PROJECT_ID=$VITE_FIREBASE_PROJECT_ID
ENV VITE_FIREBASE_STORAGE_BUCKET=$VITE_FIREBASE_STORAGE_BUCKET
ENV VITE_FIREBASE_MESSAGING_SENDER_ID=$VITE_FIREBASE_MESSAGING_SENDER_ID
ENV VITE_FIREBASE_APP_ID=$VITE_FIREBASE_APP_ID
ENV VITE_FIREBASE_MEASUREMENT_ID=$VITE_FIREBASE_MEASUREMENT_ID

COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["sh", "-c", "if [ -n \"$BACKEND_ORIGIN\" ]; then BACKEND_HOST_HDR=\"${BACKEND_HOST:-$(echo \"$BACKEND_ORIGIN\" | sed -E 's|https?://([^/]+).*|\\1|')}\"; printf 'server {\n  listen %s;\n  listen [::]:%s;\n  server_name _;\n  root /usr/share/nginx/html;\n  index index.html;\n  location /api/ {\n    proxy_pass %s/api/;\n    proxy_http_version 1.1;\n    proxy_ssl_server_name on;\n    proxy_set_header Host %s;\n    proxy_set_header X-Real-IP $remote_addr;\n    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n    proxy_set_header X-Forwarded-Proto $scheme;\n  }\n  location /ws/ {\n    proxy_pass %s/ws/;\n    proxy_http_version 1.1;\n    proxy_ssl_server_name on;\n    proxy_set_header Upgrade $http_upgrade;\n    proxy_set_header Connection \"upgrade\";\n    proxy_set_header Host %s;\n    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n    proxy_read_timeout 3600s;\n  }\n  location = /docs {\n    proxy_pass %s/docs;\n    proxy_ssl_server_name on;\n    proxy_set_header Host %s;\n  }\n  location = /openapi.json {\n    proxy_pass %s/openapi.json;\n    proxy_ssl_server_name on;\n    proxy_set_header Host %s;\n  }\n  location = /redoc {\n    proxy_pass %s/redoc;\n    proxy_ssl_server_name on;\n    proxy_set_header Host %s;\n  }\n  location / {\n    try_files $uri $uri/ /index.html;\n  }\n}\n' \"${PORT:-80}\" \"${PORT:-80}\" \"$BACKEND_ORIGIN\" \"$BACKEND_HOST_HDR\" \"$BACKEND_ORIGIN\" \"$BACKEND_HOST_HDR\" \"$BACKEND_ORIGIN\" \"$BACKEND_HOST_HDR\" \"$BACKEND_ORIGIN\" \"$BACKEND_HOST_HDR\" \"$BACKEND_ORIGIN\" \"$BACKEND_HOST_HDR\" > /etc/nginx/conf.d/default.conf; fi && exec nginx -g 'daemon off;'"]
