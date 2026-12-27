import hashlib
import io
import itertools
import struct
import zipfile
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest
from app.core.db import (
    FileDB,
    FileStatus,
    RustfsObjectDB,
    StudentDB,
    StudentFilesDB,
    ZipDB,
    ZipStatus,
)
from app.services import file as file_service
from fastapi import HTTPException
from sqlalchemy import literal_column, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.elements import Label


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


def make_zip_bytes(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, payload in entries.items():
            if isinstance(payload, tuple):
                data, date_time = payload
                info = zipfile.ZipInfo(name, date_time)
                if len(payload) > 2:
                    info.compress_type = payload[2]
                archive.writestr(info, data)
            else:
                archive.writestr(name, payload)
    return buf.getvalue()


def make_corrupt_crc_zip_bytes():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        info1 = zipfile.ZipInfo("Иванов_1/a.txt", (2024, 1, 1, 0, 0, 0))
        info1.compress_type = zipfile.ZIP_STORED
        archive.writestr(info1, b"good-data")
        info2 = zipfile.ZipInfo("Петрова_2/b.txt", (2024, 1, 2, 0, 0, 0))
        info2.compress_type = zipfile.ZIP_STORED
        archive.writestr(info2, b"corrupt-me!!")
    data = bytearray(buf.getvalue())
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        info = archive.getinfo("Петрова_2/b.txt")
        off = info.header_offset
        fnlen, extralen = struct.unpack("<HH", data[off + 26 : off + 30])
        data_start = off + 30 + fnlen + extralen
        data[data_start] ^= 0xFF
    return bytes(data)


def _attr_key(left):
    key = getattr(left, "key", None)
    if isinstance(key, str):
        return key
    prop = getattr(left, "property", None)
    columns = getattr(prop, "columns", None)
    if columns:
        return columns[0].key
    return None


def _crit_parts(crit):
    left = getattr(crit, "left", None)
    right = getattr(crit, "right", None)
    if left is None or right is None:
        return None, None
    if hasattr(right, "class_"):
        return None, None
    key = _attr_key(left)
    if key is None:
        return None, None
    if hasattr(right, "value"):
        return key, right.value
    return key, right


class FakeQuery:
    def __init__(self, session, models):
        self.session = session
        self.models = models
        self.criteria = []

    def filter(self, *criteria):
        self.criteria.extend(criteria)
        return self

    def options(self, *args, **kwargs):
        return self

    def correlate(self, *args, **kwargs):
        return self

    def scalar_subquery(self):
        return select(literal_column("1")).scalar_subquery()

    def _entity(self, model):
        return getattr(model, "class_", model)

    def _store(self, entity):
        if entity is ZipDB:
            return self.session.zips
        if entity is FileDB:
            return self.session.files
        if entity is StudentDB:
            return list(self.session.students)
        if entity is RustfsObjectDB:
            return list(self.session.rustfs_objects.values())
        if entity is StudentFilesDB:
            return self.session.student_files
        return []

    def _match(self, obj):
        for crit in self.criteria:
            key, expected = _crit_parts(crit)
            if key is None:
                continue
            if getattr(obj, key, None) != expected:
                return False
        return True

    def _matches(self):
        entity = self._entity(self.models[0])
        return [obj for obj in self._store(entity) if self._match(obj)]

    def first(self):
        matches = self._matches()
        return matches[0] if matches else None

    def all(self):
        if len(self.models) == 2 and isinstance(self.models[1], Label):
            return [
                (
                    zip_record,
                    sum(1 for f in self.session.files if f.zip_id == zip_record.id),
                )
                for zip_record in self.session.zips
            ]
        return self._matches()


class FakeSession:
    def __init__(self):
        self.zips = []
        self.files = []
        self.students = []
        self.rustfs_objects = {}
        self.student_files = []
        self.deleted = []
        self.pending = []
        self.tx = []
        self.commits = 0
        self.rollbacks = 0
        self.closed = False
        self._ids = itertools.count(1)

    def add(self, obj):
        self.pending.append(obj)

    def flush(self):
        for obj in self.pending:
            if getattr(obj, "id", None) is None:
                obj.id = next(self._ids)
            self._register(obj)
            if isinstance(obj, FileDB) and obj.rustfs_object_id is not None:
                obj.rustfs_object = next(
                    (
                        o
                        for o in self.rustfs_objects.values()
                        if o.id == obj.rustfs_object_id
                    ),
                    None,
                )
            self.tx.append(obj)
        self.pending.clear()

    def _register(self, obj):
        if isinstance(obj, ZipDB):
            self.zips.append(obj)
        elif isinstance(obj, FileDB):
            self.files.append(obj)
        elif isinstance(obj, StudentDB):
            self.students.append(obj)
        elif isinstance(obj, RustfsObjectDB):
            self.rustfs_objects[(obj.object_key, obj.bucket)] = obj
        elif isinstance(obj, StudentFilesDB):
            self.student_files.append(obj)

    def _unregister(self, obj):
        if isinstance(obj, ZipDB):
            if obj in self.zips:
                self.zips.remove(obj)
        elif isinstance(obj, FileDB):
            if obj in self.files:
                self.files.remove(obj)
        elif isinstance(obj, StudentDB):
            if obj in self.students:
                self.students.remove(obj)
        elif isinstance(obj, RustfsObjectDB):
            self.rustfs_objects.pop((obj.object_key, obj.bucket), None)
        elif isinstance(obj, StudentFilesDB) and obj in self.student_files:
            self.student_files.remove(obj)

    def commit(self):
        if self.pending:
            self.flush()
        self.tx.clear()
        self.commits += 1

    def rollback(self):
        for obj in reversed(self.tx):
            self._unregister(obj)
        self.tx.clear()
        self.pending.clear()
        self.rollbacks += 1

    def get(self, model, pk):
        entity = getattr(model, "class_", model)
        for obj in self._store_for(entity):
            if getattr(obj, "id", None) == pk:
                return obj
        return None

    def _store_for(self, entity):
        if entity is ZipDB:
            return self.zips
        if entity is FileDB:
            return self.files
        if entity is StudentDB:
            return list(self.students)
        if entity is RustfsObjectDB:
            return list(self.rustfs_objects.values())
        return []

    def delete(self, obj):
        self.deleted.append(obj)
        if isinstance(obj, ZipDB):
            if obj in self.zips:
                self.zips.remove(obj)
            removed = [f for f in self.files if f.zip_id == obj.id]
            for f in removed:
                self.files.remove(f)
            file_ids = {f.id for f in removed}
            self.student_files = [
                link for link in self.student_files if link.file_id not in file_ids
            ]
        elif isinstance(obj, FileDB):
            if obj in self.files:
                self.files.remove(obj)
            self.student_files = [
                link for link in self.student_files if link.file_id != obj.id
            ]
        elif isinstance(obj, RustfsObjectDB):
            for key, value in list(self.rustfs_objects.items()):
                if value is obj:
                    del self.rustfs_objects[key]
        elif isinstance(obj, StudentDB) and obj in self.students:
            self.students.remove(obj)

    def query(self, *models):
        return FakeQuery(self, models)

    def close(self):
        self.closed = True


@pytest.fixture()
def session(monkeypatch):
    fake = FakeSession()
    monkeypatch.setattr(file_service, "SessionLocal", lambda: fake)
    return fake


@pytest.fixture()
def s3(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(file_service, "s3_client", client)
    return client


def make_zip_record(session, name="archive.zip"):
    record = ZipDB(name=name, status=ZipStatus.PROCESSING)
    session.add(record)
    session.flush()
    session.commit()
    return record


def process(session, data: bytes, zip_id: int):
    file_service._process_zip(zip_id, data)


def test_latest_entry_datetime_uses_root_level_files():
    data = make_zip_bytes(
        {
            "loose.txt": (b"x", (2024, 1, 1, 0, 0, 0)),
            "dir/nested.txt": (b"y", (2024, 6, 15, 12, 0, 0)),
        }
    )
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert file_service._latest_entry_datetime(archive) == datetime(
            2024, 6, 15, 12, 0, 0
        )


def test_latest_entry_datetime_only_dirs_returns_none():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr(zipfile.ZipInfo("d1/", (2024, 1, 1, 0, 0, 0)), b"")
        archive.writestr(zipfile.ZipInfo("d2/", (2025, 12, 31, 23, 58, 0)), b"")
    buf.seek(0)
    with zipfile.ZipFile(buf) as archive:
        assert file_service._latest_entry_datetime(archive) is None


def test_latest_entry_datetime_equal_dates():
    dt = (2024, 3, 3, 3, 3, 2)
    data = make_zip_bytes(
        {
            "a/f1.txt": (b"1", dt),
            "b/f2.txt": (b"2", dt),
        }
    )
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert file_service._latest_entry_datetime(archive) == datetime(*dt)


def test_upload_zip_rejects_non_zip_extension():
    db = MagicMock()
    with pytest.raises(HTTPException) as exc:
        file_service.upload_zip(db, io.BytesIO(b"data"), "works.rar")
    assert exc.value.status_code == 400
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_upload_zip_rejects_non_zip_content():
    db = MagicMock()
    with pytest.raises(HTTPException) as exc:
        file_service.upload_zip(db, io.BytesIO(b"not a zip"), "broken.zip")
    assert exc.value.status_code == 400
    db.add.assert_not_called()


def test_upload_zip_success_starts_background_processing(monkeypatch):
    db = MagicMock()
    db.refresh.side_effect = lambda obj: setattr(obj, "id", 42)
    mock_process = MagicMock()
    monkeypatch.setattr(file_service, "_process_zip", mock_process)

    data = make_zip_bytes({"Иванов_1/a.txt": (b"x", (2024, 5, 1, 10, 0, 0))})
    record = file_service.upload_zip(db, io.BytesIO(data), "group.zip")

    assert isinstance(record, ZipDB)
    assert record.id == 42
    assert record.name == "group.zip"
    assert record.status == ZipStatus.PROCESSING
    assert record.date == datetime(2024, 5, 1, 10, 0, 0)
    db.add.assert_called_once()
    db.commit.assert_called_once()

    import time

    for _ in range(100):
        if mock_process.called:
            break
        time.sleep(0.02)
    mock_process.assert_called_once_with(42, data)


def test_upload_zip_accepts_uppercase_extension():
    db = MagicMock()
    db.refresh.side_effect = lambda obj: setattr(obj, "id", 1)
    with patch.object(file_service, "_process_zip"):
        record = file_service.upload_zip(
            db, io.BytesIO(make_zip_bytes({"a_1/f.txt": b"x"})), "WORKS.ZIP"
        )
    assert record.name == "WORKS.ZIP"


def test_upload_zip_empty_archive_has_no_explicit_date():
    db = MagicMock()
    db.refresh.side_effect = lambda obj: setattr(obj, "id", 1)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w"):
        pass
    with patch.object(file_service, "_process_zip"):
        record = file_service.upload_zip(db, buf, "empty.zip")
    assert record.date is None
    assert record.status == ZipStatus.PROCESSING


def test_process_zip_completes_and_links_students(session, s3):
    data = make_zip_bytes(
        {
            "Иванов Иван_101/report.pdf": (b"pdf-bytes", (2024, 5, 1, 10, 0, 0)),
            "Иванов Иван_101/deep/nested.txt": (b"deep", (2024, 5, 2, 10, 0, 0)),
            "Сидоров Сидор/no_id/essay.docx": (b"docx", (2024, 5, 3, 10, 0, 0)),
        }
    )
    record = make_zip_record(session)
    process(session, data, record.id)

    assert record.status == ZipStatus.COMPLETED
    assert session.commits >= 1
    assert session.closed is True

    assert {s.fullname for s in session.students} == {
        "Иванов Иван",
        "Сидоров Сидор",
    }
    assert len(session.files) == 3
    assert {f.name for f in session.files} == {
        "report.pdf",
        "nested.txt",
        "essay.docx",
    }
    assert len(session.student_files) == 3
    for link in session.student_files:
        student = next(s for s in session.students if s.id == link.student_id)
        assert student.fullname in {"Иванов Иван", "Сидоров Сидор"}

    ivanov = next(s for s in session.students if s.fullname == "Иванов Иван")
    ivanov_links = [
        link for link in session.student_files if link.student_id == ivanov.id
    ]
    assert len(ivanov_links) == 2

    for obj in session.rustfs_objects.values():
        assert obj.status == FileStatus.NOT_EXTRACTED
        assert obj.size > 0
        assert obj.extension in {".pdf", ".txt", ".docx"}

    uploaded_keys = [c.args[2] for c in s3.upload_fileobj.call_args_list]
    assert set(uploaded_keys) == {
        hashlib.sha512(b"pdf-bytes").hexdigest(),
        hashlib.sha512(b"deep").hexdigest(),
        hashlib.sha512(b"docx").hexdigest(),
    }
    for c in s3.upload_fileobj.call_args_list:
        assert c.kwargs["ExtraArgs"]["ContentType"] is not None


def test_process_zip_skips_root_files_and_macosx(session, s3):
    data = make_zip_bytes(
        {
            "root_file.txt": b"root",
            "__MACOSX/Иванов_1/._report.pdf": b"mac",
            "Иванов_1/report.pdf": b"real",
        }
    )
    record = make_zip_record(session)
    process(session, data, record.id)

    assert record.status == ZipStatus.COMPLETED
    assert [f.name for f in session.files] == ["report.pdf"]
    assert len(session.students) == 1
    assert s3.upload_fileobj.call_count == 1


def test_process_zip_backslash_separators(session, s3):
    data = make_zip_bytes({"Иванов_1\\dir\\file.txt": b"data"})
    record = make_zip_record(session)
    process(session, data, record.id)

    assert record.status == ZipStatus.COMPLETED
    assert [f.name for f in session.files] == ["file.txt"]
    assert {s.fullname for s in session.students} == {"Иванов"}


def test_process_zip_folder_name_edge_cases(session, s3):
    data = make_zip_bytes(
        {
            "_underscored/file.txt": b"1",
            "ПростоФамилия/работа.txt": b"2",
            "Иванов_1/глубоко/вложено/file.txt": b"3",
        }
    )
    record = make_zip_record(session)
    process(session, data, record.id)

    assert record.status == ZipStatus.COMPLETED
    students = {s.fullname for s in session.students}
    assert "_underscored" in students
    assert "ПростоФамилия" in students
    assert "Иванов" in students
    assert {f.name for f in session.files} == {"file.txt", "работа.txt"}


def test_process_zip_same_fullname_different_ids_are_different_students(session, s3):
    data = make_zip_bytes(
        {
            "Иванов Иван_101/a.txt": b"1",
            "Иванов Иван_102/b.txt": b"2",
            "Иванова Анна_103/c.txt": b"3",
        }
    )
    record = make_zip_record(session)
    process(session, data, record.id)

    assert record.status == ZipStatus.COMPLETED
    assert len(session.students) == 3
    ivanovs = [s for s in session.students if s.fullname == "Иванов Иван"]
    assert len(ivanovs) == 2

    file_a = next(f for f in session.files if f.name == "a.txt")
    file_b = next(f for f in session.files if f.name == "b.txt")
    link_a = next(l for l in session.student_files if l.file_id == file_a.id)
    link_b = next(l for l in session.student_files if l.file_id == file_b.id)
    assert link_a.student_id != link_b.student_id
    assert {link_a.student_id, link_b.student_id} == {s.id for s in ivanovs}


def test_process_zip_dedup_same_content_keeps_first_extension(session, s3):
    data = make_zip_bytes(
        {
            "Иванов_1/report.pdf": b"same-bytes",
            "Петрова_2/report.docx": b"same-bytes",
        }
    )
    record = make_zip_record(session)
    process(session, data, record.id)

    assert record.status == ZipStatus.COMPLETED
    assert len(session.rustfs_objects) == 1
    obj = next(iter(session.rustfs_objects.values()))
    assert obj.extension == ".pdf"
    assert s3.upload_fileobj.call_count == 1
    assert len(session.files) == 2
    assert {f.rustfs_object_id for f in session.files} == {obj.id}


def test_process_zip_no_extension_file(session, s3):
    data = make_zip_bytes({"Иванов_1/noext": b"raw"})
    record = make_zip_record(session)
    process(session, data, record.id)

    assert record.status == ZipStatus.COMPLETED
    obj = next(iter(session.rustfs_objects.values()))
    assert obj.extension == ""
    c = s3.upload_fileobj.call_args
    assert c.kwargs["ExtraArgs"]["ContentType"] == "application/octet-stream"


def test_process_zip_broken_archive_marks_failed(session, s3):
    record = make_zip_record(session)
    process(session, b"not a zip at all", record.id)

    assert record.status == ZipStatus.FAILED
    assert session.files == []
    assert session.students == []
    assert session.rustfs_objects == {}
    assert session.rollbacks == 0
    s3.upload_fileobj.assert_not_called()


def test_process_zip_unknown_id_is_noop(session, s3):
    process(session, make_zip_bytes({"a_1/f.txt": b"x"}), 999999)
    assert session.zips == []
    assert session.files == []
    assert session.commits == 0
    s3.upload_fileobj.assert_not_called()


def test_process_zip_corrupt_entry_marks_failed_and_cleans_s3(session, s3):
    record = make_zip_record(session)
    process(session, make_corrupt_crc_zip_bytes(), record.id)

    assert record.status == ZipStatus.FAILED
    assert session.files == []
    assert session.students == []
    assert session.rustfs_objects == {}
    assert session.student_files == []
    assert session.rollbacks == 1

    good_key = hashlib.sha512(b"good-data").hexdigest()
    s3.upload_fileobj.assert_called_once()
    assert s3.upload_fileobj.call_args.args[2] == good_key
    s3.delete_object.assert_called_once()
    assert s3.delete_object.call_args.kwargs["Key"] == good_key


def test_fetch_zips_returns_files_count(session):
    z1 = make_zip_record(session, "one.zip")
    z2 = make_zip_record(session, "two.zip")
    for name, zip_id in (
        ("a.txt", z1.id),
        ("b.txt", z1.id),
        ("c.txt", z1.id),
    ):
        session.add(FileDB(name=name, zip_id=zip_id, rustfs_object_id=1))
    session.commit()

    rows = file_service.fetch_zips(session)
    counts = {row[0].id: row[1] for row in rows}
    assert counts[z1.id] == 3
    assert counts[z2.id] == 0


def test_fetch_zip_by_id_returns_record(session):
    record = make_zip_record(session, "one.zip")
    file_db = FileDB(name="report.pdf", zip_id=record.id, rustfs_object_id=1)
    session.add(file_db)
    session.flush()
    record.files = [file_db]
    file_db.students = []
    session.commit()

    result = file_service.fetch_zip_by_id(session, record.id)
    assert result is record
    assert len(result.files) == 1


def test_fetch_zip_by_id_missing_raises_404(session):
    with pytest.raises(HTTPException) as exc:
        file_service.fetch_zip_by_id(session, 424242)
    assert exc.value.status_code == 404


def test_delete_zip_by_id_removes_zip_and_orphan_object(session, s3):
    data = make_zip_bytes({"Иванов_1/report.pdf": b"payload"})
    record = make_zip_record(session)
    process(session, data, record.id)
    assert record.status == ZipStatus.COMPLETED

    file_service.delete_zip_by_id(session, record.id)

    assert session.zips == []
    assert session.files == []
    assert session.student_files == []
    assert session.rustfs_objects == {}
    assert {s.fullname for s in session.students} == {"Иванов"}

    key = hashlib.sha512(b"payload").hexdigest()
    s3.delete_object.assert_called_once()
    assert s3.delete_object.call_args.kwargs["Key"] == key

    with pytest.raises(HTTPException) as exc:
        file_service.fetch_zip_by_id(session, record.id)
    assert exc.value.status_code == 404


def test_delete_zip_by_id_keeps_shared_object(session, s3):
    data = make_zip_bytes({"Иванов_1/same.bin": b"shared-content"})
    r1 = make_zip_record(session, "first.zip")
    r2 = make_zip_record(session, "second.zip")
    process(session, data, r1.id)
    process(session, data, r2.id)
    assert len(session.rustfs_objects) == 1
    assert len(session.files) == 2
    s3.delete_object.reset_mock()

    file_service.delete_zip_by_id(session, r1.id)
    assert len(session.rustfs_objects) == 1
    assert len(session.files) == 1
    s3.delete_object.assert_not_called()

    file_service.delete_zip_by_id(session, r2.id)
    assert session.rustfs_objects == {}
    key = hashlib.sha512(b"shared-content").hexdigest()
    s3.delete_object.assert_called_once()
    assert s3.delete_object.call_args.kwargs["Key"] == key


def test_delete_zip_by_id_missing_raises_404(session):
    with pytest.raises(HTTPException) as exc:
        file_service.delete_zip_by_id(session, 31337)
    assert exc.value.status_code == 404


def test_zips_router_requires_admin():
    from app.api.v1.routers import zips as zips_router

    dependencies = [dep.dependency for dep in zips_router.router.dependencies]
    assert zips_router.require_admin in dependencies
