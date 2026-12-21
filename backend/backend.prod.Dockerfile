FROM python:3.12-slim

WORKDIR /app

# Показываем порт (необязательно)
EXPOSE 8060

ENV PYTHONUNBUFFERED=1

COPY requirements.txt .

RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

COPY . .

# release режим без hot-reload
CMD ["uvicorn", "main:app", "--log-level", "warning", "--host", "0.0.0.0", "--port", "8060"]
