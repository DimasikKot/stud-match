from botocore.exceptions import ClientError

from app.services.file import _is_missing_object_error


def _client_error(code: str) -> ClientError:
    return ClientError({"Error": {"Code": code}}, "HeadObject")


def test_is_missing_object_error_missing_codes():
    for code in ("NoSuchKey", "NoSuchBucket", "404", "NotFound", "NoSuchVersion"):
        assert _is_missing_object_error(_client_error(code)) is True


def test_is_missing_object_error_other_codes():
    for code in ("AccessDenied", "InternalError", "SlowDown", ""):
        assert _is_missing_object_error(_client_error(code)) is False
