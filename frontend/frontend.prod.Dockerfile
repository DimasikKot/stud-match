# Прод сборка фронтенда для arm64 rpi5
# Статика собирается внутри образа, раздача через vite preview на порту 5100
# Для локальной разработки с hot reload используется frontend.Dockerfile

FROM node:24-slim AS build
WORKDIR /app

ARG VITE_BACKEND_URL
ENV VITE_BACKEND_URL=${VITE_BACKEND_URL}

COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM node:24-slim
WORKDIR /app
ENV NODE_ENV=production

COPY --from=build /app /app

EXPOSE 5100
CMD ["npm", "run", "preview", "--", "--host", "--port", "5100", "--strictPort"]
