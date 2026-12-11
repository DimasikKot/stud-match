import json
import ssl
import urllib.request

from app.config import settings
from app.model import model_version_for, run_distribution


def _ssl_context(url: str) -> ssl.SSLContext | None:
    if not url.startswith("https://"):
        return None
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def _auth_headers() -> dict:
    return {"Authorization": f"Bearer {settings.KAFKA_ACCESS_TOKEN}"}


def _backend_get(path: str) -> dict:
    url = f"{settings.BACKEND_URL}{path}"
    request = urllib.request.Request(url, headers=_auth_headers())
    with urllib.request.urlopen(
        request, timeout=60, context=_ssl_context(url)
    ) as response:
        return json.loads(response.read())


def _backend_post(path: str, payload: dict) -> dict:
    url = f"{settings.BACKEND_URL}{path}"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            **_auth_headers(),
        },
        method="POST",
    )
    with urllib.request.urlopen(
        request, timeout=60, context=_ssl_context(url)
    ) as response:
        return json.loads(response.read())


def _send_status(distribution_id: int, status: str) -> bool:
    try:
        body = _backend_post(
            f"/internal/distributions/{distribution_id}/result",
            {"status": status},
        )
        return bool(body.get("success"))
    except Exception as exc:
        print(
            f"[distribution] {distribution_id}: "
            f"не удалось отправить статус {status}: {exc}",
            flush=True,
        )
        return False


def _send_result(payload: dict) -> bool:
    try:
        body = _backend_post(
            f"/internal/distributions/{payload['distribution_id']}/result",
            payload,
        )
        if not body.get("success"):
            print(
                f"[distribution] {payload.get('distribution_id')}: "
                f"бекенд не смог сохранить результат: {body.get('detail')}",
                flush=True,
            )
            return False
        return True
    except Exception as exc:
        print(
            f"[distribution] {payload.get('distribution_id')}: "
            f"не удалось отправить результат: {exc}",
            flush=True,
        )
        return False


def task(task: dict) -> bool:
    distribution_id = task["distribution_id"]
    print(f"[distribution] Processing {distribution_id}", flush=True)

    if not _send_status(distribution_id, "distributing"):
        return False

    algorithm_settings = None
    try:
        entities = _backend_get(f"/internal/distributions/{distribution_id}/entities")
        algorithm_settings = entities.get("settings")
        result_set = run_distribution(
            entities.get("students") or [],
            entities.get("teachers") or [],
            entities.get("projects") or [],
            entities.get("settings"),
        )
        payload = {
            "distribution_id": distribution_id,
            "result_set": result_set,
            "status": "distributed",
            "model_version": model_version_for(algorithm_settings),
        }
    except Exception as exc:
        print(f"[distribution] {distribution_id} failed: {exc}", flush=True)
        payload = {
            "distribution_id": distribution_id,
            "status": "failed",
            "model_version": model_version_for(algorithm_settings),
        }

    if _send_result(payload):
        print(f"+ {distribution_id} {payload['status']}", flush=True)
        return True
    return False
