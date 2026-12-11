import json
import ssl
import urllib.request

from app.config import settings
from app.extract import SkippedFile, extract_text, limit_chunks, split_chunks
from app.llm import MODEL_VERSION, extract_chunk_categories


class TaskResponse:
    def __init__(
        self,
        rustfs_object_id: int,
        status: str,
        feature_set: dict | None,
        model_version: str,
    ):
        self.rustfs_object_id = rustfs_object_id
        self.status = status
        self.feature_set = feature_set
        self.model_version = model_version


def _ssl_context(url: str) -> ssl.SSLContext | None:
    if not url.startswith("https://"):
        return None
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def _auth_headers() -> dict:
    return {"Authorization": f"Bearer {settings.KAFKA_ACCESS_TOKEN}"}


def _backend_get(url: str, timeout: int = 60):
    request = urllib.request.Request(url, headers=_auth_headers())
    return urllib.request.urlopen(request, timeout=timeout, context=_ssl_context(url))


def _backend_post(url: str, payload: dict, timeout: int = 60) -> dict:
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
        request, timeout=timeout, context=_ssl_context(url)
    ) as response:
        return json.loads(response.read())


def _result(rustfs_object_id: int, status: str, feature_set: dict | None) -> dict:
    return TaskResponse(
        rustfs_object_id=rustfs_object_id,
        status=status,
        feature_set=feature_set,
        model_version=MODEL_VERSION,
    ).__dict__


def task(task: dict) -> bool:
    rustfs_object_id = task["rustfs_object_id"]
    extension = task["extension"]
    print(
        f"[features-mbart] Processing object {rustfs_object_id} with extension {extension}, model version: {MODEL_VERSION}",
        flush=True,
    )

    try:
        url = f"{settings.BACKEND_URL}/internal/rustfs-objects/{rustfs_object_id}"
        with _backend_get(url) as response:
            body = json.loads(response.read())
        if not body.get("success"):
            raise RuntimeError(f"backend ответил success=false: {body}")

        if _already_extracted(body):
            payload = _result(rustfs_object_id, "extracted", None)
        else:
            try:
                text = extract_text(extension, read_content(rustfs_object_id))
            except SkippedFile as skipped:
                payload = _result(
                    rustfs_object_id,
                    "skipped",
                    {"skills": {}, "skipped": str(skipped)},
                )
            else:
                skills = analyze_text(rustfs_object_id, text)
                payload = _result(
                    rustfs_object_id,
                    "extracted",
                    {"skills": skills},
                )
    except Exception as exc:
        print(f"[features-mbart] object {rustfs_object_id} failed: {exc}", flush=True)
        payload = _result(
            rustfs_object_id,
            "failed",
            {"error": str(exc) or type(exc).__name__},
        )

    try:
        url = (
            f"{settings.BACKEND_URL}/internal/rustfs-objects/{rustfs_object_id}/result"
        )
        body = _backend_post(url, payload)
        if not body.get("success"):
            print(
                f"[features-mbart] object {rustfs_object_id}: "
                f"бекенд не смог сохранить результат: {body.get('detail')}",
                flush=True,
            )
            return False
        print(f"+ {rustfs_object_id} {payload['status']}", flush=True)
        return True
    except Exception as exc:
        print(
            f"[features-mbart] object {rustfs_object_id}: "
            f"не удалось отправить результат: {exc}",
            flush=True,
        )
        return False


def _already_extracted(body: dict) -> bool:
    """True, если объект уже извлечён этой же версией модели.

    В БД model_version хранится как '<MODEL_VERSION>' или в старом формате
    '<дата время> <MODEL_VERSION>', поэтому сравниваем часть после первых двух слов."""
    if body.get("status") != "extracted":
        return False
    stored = body.get("model_version") or ""
    parts = stored.split(" ", 2)
    version = parts[2] if len(parts) == 3 else stored
    return version == MODEL_VERSION


def analyze_text(rustfs_object_id: int, text: str) -> tuple[dict, int, int]:
    chunks = limit_chunks(
        split_chunks(text, settings.CHUNK_CHARS, settings.CHUNK_OVERLAP_CHARS),
        settings.MAX_CHUNKS_PER_FILE,
    )
    per_chunk: list[dict] = []
    failed = 0
    for index, chunk in enumerate(chunks, start=1):
        try:
            per_chunk.append(extract_chunk_categories(chunk))
        except Exception as exc:
            failed += 1
            print(
                f"[features-mbart] object {rustfs_object_id} chunk {index}/{len(chunks)}: "
                f"ошибка обработки: {exc}",
                flush=True,
            )
    if chunks and failed == len(chunks):
        raise RuntimeError("модель не вернула результат ни для одного чанка")
    return merge_categories(per_chunk), len(chunks), failed


def merge_categories(per_chunk: list[dict]) -> dict:
    merged: dict[str, list[str]] = {}
    for categories in per_chunk:
        for category, tags in categories.items():
            bucket = merged.setdefault(category, [])
            existing = {tag.lower() for tag in bucket}
            for tag in tags:
                if tag.lower() not in existing:
                    bucket.append(tag)
                    existing.add(tag.lower())
    return merged


def read_content(rustfs_object_id: int) -> bytes:
    url = f"{settings.BACKEND_URL}/internal/rustfs-objects/{rustfs_object_id}/content"
    buffer = bytearray()
    with _backend_get(url, timeout=120) as response:
        while chunk := response.read(64 * 1024):
            buffer += chunk
            if len(buffer) > settings.MAX_FILE_BYTES:
                raise RuntimeError("размер файла превышает допустимый предел")
    return bytes(buffer)
