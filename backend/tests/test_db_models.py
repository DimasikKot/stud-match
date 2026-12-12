from types import SimpleNamespace

from app.core.db import FileDB, RustfsObjectDB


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


def test_rustfs_object_student_fullnames_collects_unique_students():
    own_student = SimpleNamespace(id=1, fullname="Иванов Иван")
    other_student = SimpleNamespace(id=2, fullname="Петров Петр")
    third_student = SimpleNamespace(id=3, fullname="Сидоров Сидор")
    obj = SimpleNamespace(
        files=[
            SimpleNamespace(students=[own_student]),
            SimpleNamespace(students=[other_student, own_student]),
            SimpleNamespace(students=[other_student, third_student]),
        ]
    )

    assert RustfsObjectDB.student_fullnames.fget(obj) == [
        "Иванов Иван",
        "Петров Петр",
        "Сидоров Сидор",
    ]


def test_file_db_other_student_fullnames_excludes_own_students():
    own_student = SimpleNamespace(id=1, fullname="Иванов Иван")
    file_db = SimpleNamespace(
        students=[own_student],
        rustfs_object=SimpleNamespace(
            student_fullnames=["Иванов Иван", "Петров Петр", "Сидоров Сидор"]
        ),
    )

    assert FileDB.other_student_fullnames.fget(file_db) == [
        "Петров Петр",
        "Сидоров Сидор",
    ]


def test_file_db_other_student_fullnames_excludes_all_own_students():
    first_student = SimpleNamespace(id=1, fullname="Иванов Иван")
    second_student = SimpleNamespace(id=2, fullname="Петров Петр")
    file_db = SimpleNamespace(
        students=[first_student, second_student],
        rustfs_object=SimpleNamespace(
            student_fullnames=["Иванов Иван", "Петров Петр", "Сидоров Сидор"]
        ),
    )

    assert FileDB.other_student_fullnames.fget(file_db) == ["Сидоров Сидор"]


def test_file_db_other_student_fullnames_empty_without_others():
    own_student = SimpleNamespace(id=1, fullname="Иванов Иван")
    file_db = SimpleNamespace(
        students=[own_student],
        rustfs_object=SimpleNamespace(student_fullnames=["Иванов Иван"]),
    )

    assert FileDB.other_student_fullnames.fget(file_db) == []
