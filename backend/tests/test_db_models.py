from types import SimpleNamespace

from app.core.db import RustfsObjectDB


def test_rustfs_object_filename_uses_first_file_name():
    obj = SimpleNamespace(
        object_key="abc123",
        extension="pdf",
        files=[SimpleNamespace(name="report")],
    )
    name = RustfsObjectDB.filename.fget(obj)
    assert name == "report.pdf"


def test_rustfs_object_filename_no_duplicate_extension():
    obj = SimpleNamespace(
        object_key="abc123",
        extension=".PDF",
        files=[SimpleNamespace(name="Report.PDF")],
    )
    name = RustfsObjectDB.filename.fget(obj)
    assert name == "Report.PDF"


def test_rustfs_object_filename_fallback_to_object_key():
    obj = SimpleNamespace(object_key="abc123", extension="docx", files=[])
    name = RustfsObjectDB.filename.fget(obj)
    assert name == "abc123.docx"


def test_rustfs_object_filename_no_extension():
    obj = SimpleNamespace(object_key="abc123", extension="", files=[])
    name = RustfsObjectDB.filename.fget(obj)
    assert name == "abc123"
