#!/usr/bin/env bash
# Полное пересоздание кластера sm-kafka.
# Останавливает контейнер, стирает ./kafka/data и поднимает sm-kafka заново.
# При старте entrypoint форматирует KRaft хранилище и применяет auth.conf
# с нуля, поэтому убранные из конфига user/topic/acl исчезают,
# а данные топиков сбрасываются.
#
# Использование из корня репозитория:
#   bash kafka/recreate.sh [compose файл]
set -euo pipefail

cd "$(dirname "$0")/.."

COMPOSE_FILE="${1:-s.rpi5.docker-compose.yaml}"
COMPOSE="docker compose -f ${COMPOSE_FILE}"

echo "=== [kafka] stop sm-kafka ==="
$COMPOSE stop sm-kafka

if [ -d ./kafka/data ]; then
  echo "=== [kafka] wipe ./kafka/data ==="
  sudo find ./kafka/data -mindepth 1 -delete
else
  mkdir -p ./kafka/data
fi

echo "=== [kafka] up sm-kafka ==="
$COMPOSE up -d --no-deps --force-recreate sm-kafka

echo "=== [kafka] done ==="
