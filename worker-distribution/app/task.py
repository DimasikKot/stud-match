import json
import ssl
import urllib.request

from app.config import settings
from app.model import MODEL_VERSION, run_distribution

from kafka import KafkaProducer


def _ssl_context(url: str) -> ssl.SSLContext | None:
    if not url.startswith("https://"):
        return None
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def _backend_get(path: str) -> dict:
    url = f"{settings.BACKEND_URL}{path}"
    with urllib.request.urlopen(url, timeout=60, context=_ssl_context(url)) as response:
        return json.loads(response.read())


def _send_result(producer: KafkaProducer, payload: dict) -> bool:
    try:
        producer.send(settings.KAFKA_RESULTS_TOPIC, payload).get(timeout=10)
        return True
    except Exception as exc:
        print(
            f"[distribution] {payload.get('distribution_id')}: "
            f"не удалось отправить результат: {exc}",
            flush=True,
        )
        return False


def task(producer: KafkaProducer, task: dict) -> bool:
    distribution_id = task["distribution_id"]
    print(f"[distribution] Processing {distribution_id}", flush=True)

    if not _send_result(
        producer, {"distribution_id": distribution_id, "status": "distributing"}
    ):
        return False

    try:
        entities = _backend_get(f"/internal/distributions/{distribution_id}/entities")
        result_set = run_distribution(
            entities.get("students") or [],
            entities.get("teachers") or [],
            entities.get("projects") or [],
        )
        payload = {
            "distribution_id": distribution_id,
            "result_set": result_set,
            "status": "distributed",
            "model_version": MODEL_VERSION,
        }
    except Exception as exc:
        print(f"[distribution] {distribution_id} failed: {exc}", flush=True)
        payload = {
            "distribution_id": distribution_id,
            "status": "failed",
            "model_version": MODEL_VERSION,
        }

    if _send_result(producer, payload):
        print(f" + {distribution_id} {payload['status']}", flush=True)
        return True
    return False
