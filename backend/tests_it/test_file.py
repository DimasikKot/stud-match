import io
import time
import uuid
import zipfile

API_ZIPS = "/api/v1/zips"
API_FILES = "/api/v1/files"
API_STUDENTS = "/api/v1/students"


def _zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buffer.getvalue()


def _upload_zip(client, filename: str, data: bytes):
    return client.post(
        f"{API_ZIPS}/",
        files=[("files", (filename, data, "application/zip"))],
    )


def _wait_zip_status(client, zip_id: int, timeout: float = 60.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        response = client.get(f"{API_ZIPS}/{zip_id}")
        assert response.status_code == 200, response.text
        data = response.json()
        if data["status"] in ("completed", "failed"):
            return data
        time.sleep(1)
    raise AssertionError(f"Zip {zip_id} не завершился за {timeout} сек")


def test_upload_non_zip_rejected(admin_client):
    response = _upload_zip(admin_client, "not-a-zip.txt", b"data")
    assert response.status_code == 400


def test_upload_invalid_zip_rejected(admin_client):
    response = _upload_zip(admin_client, "broken.zip", b"not a zip content")
    assert response.status_code == 400


def test_upload_zip_processes_files(admin_client):
    fullname = f"Тестовый Студент {uuid.uuid4().hex[:6]}"
    content = f"работа {uuid.uuid4().hex}".encode()
    archive = _zip_bytes({f"{fullname}_id001/report.txt": content})

    response = _upload_zip(admin_client, "pytest-works.zip", archive)
    assert response.status_code == 200, response.text
    zip_data = response.json()[0]
    zip_id = zip_data["id"]

    try:
        result = _wait_zip_status(admin_client, zip_id)
        assert result["status"] == "completed", result
        assert result["files_count"] == 1
        assert result["files"][0]["name"] == "report.txt"
        assert result["files"][0]["student_fullname"] == fullname

        file_id = result["files"][0]["id"]
        response = admin_client.get(f"{API_FILES}/{file_id}/download")
        assert response.status_code == 200, response.text
        assert response.content == content
    finally:
        admin_client.delete(f"{API_ZIPS}/{zip_id}")
        _delete_student_by_fullname(admin_client, fullname)


def _delete_student_by_fullname(admin_client, fullname: str) -> None:
    response = admin_client.get(f"{API_STUDENTS}/", params={"search": fullname})
    if response.status_code != 200:
        return
    for student in response.json()["data"]:
        if student["fullname"] == fullname:
            admin_client.delete(f"{API_STUDENTS}/{student['id']}")


def test_upload_zip_requires_admin(teacher):
    archive = _zip_bytes({"Иванов Иван_id001/a.txt": b"x"})
    response = _upload_zip(teacher["client"], "works.zip", archive)
    assert response.status_code == 403
