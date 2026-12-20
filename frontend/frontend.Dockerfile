# Используем Node.js
FROM node:26.15.1-slim

# Обновляем системные пакеты для закрытия известных уязвимостей
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

# Устанавливаем рабочую директорию
WORKDIR /app

# Показываем порт (необязательно)
EXPOSE 5173

# Сначала копируем зависимости для кеширования
COPY package*.json ./

# Копируем остальное
COPY . .

# Запускаем страницу
CMD ["sh", "-c", "npm install && npm run dev -- --host"]
