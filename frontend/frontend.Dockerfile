# Используем Node.js
FROM node:24-slim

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
