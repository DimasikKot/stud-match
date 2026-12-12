import io
import zipfile
from datetime import datetime

from app.services.file import _is_missing_object_error, _latest_entry_datetime
from botocore.exceptions import ClientError


def _client_error(code: str) -> ClientError:
    return ClientError({"Error": {"Code": code}}, "HeadObject")


def test_is_missing_object_error_missing_codes():
    for code in ("NoSuchKey", "NoSuchBucket", "404", "NotFound", "NoSuchVersion"):
        assert _is_missing_object_error(_client_error(code)) is True


def test_is_missing_object_error_other_codes():
    for code in ("AccessDenied", "InternalError", "SlowDown", ""):
        assert _is_missing_object_error(_client_error(code)) is False


def _make_zip(entries: dict[str, tuple]) -> zipfile.ZipFile:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, date_time in entries.items():
            info = zipfile.ZipInfo(name, date_time)
            archive.writestr(info, b"data")
    buffer.seek(0)
    return zipfile.ZipFile(buffer)


def test_latest_entry_datetime_returns_max():
    archive = _make_zip(
        {
            "a/file1.txt": (2024, 1, 10, 12, 0, 0),
            "b/file2.txt": (2024, 3, 5, 8, 30, 0),
            "c/file3.txt": (2024, 2, 20, 18, 0, 0),
        }
    )
    with archive:
        assert _latest_entry_datetime(archive) == datetime(2024, 3, 5, 8, 30, 0)


def test_latest_entry_datetime_skips_dirs():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(zipfile.ZipInfo("dir/", (2025, 6, 1, 0, 0, 0)), b"")
        archive.writestr(zipfile.ZipInfo("dir/file.txt", (2024, 4, 2, 10, 0, 0)), b"x")
    buffer.seek(0)
    with zipfile.ZipFile(buffer) as archive:
        assert _latest_entry_datetime(archive) == datetime(2024, 4, 2, 10, 0, 0)


def test_latest_entry_datetime_empty():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w"):
        pass
    buffer.seek(0)
    with zipfile.ZipFile(buffer) as archive:
        assert _latest_entry_datetime(archive) is None
