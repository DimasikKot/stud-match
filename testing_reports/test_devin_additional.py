import anyio
from app.core.database import Base
from app.core.db import (
    DistributionDB,
    DistributionStatus,
    FileStatus,
    ProjectDB,
    StudentDB,
    UserDB,
)
from app.services import distribution as distribution_service
from app.services import file as file_service
from app.services import kafka
from app.services import rustfs_object as rustfs_service
from app.services.distribution import (
    apply_distribution_result,
    fetch_distribution_entities,
    run_distribution,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.responses import StreamingResponse


class FakeBody:
    def __init__(self, chunks):
        self._chunks = iter(chunks)
        self.closed = False

    def read(self, size):
        try:
            return next(self._chunks)
        except StopIteration:
            return b""

    def close(self):
        self.closed = True


def test_stream_rustfs_object_sends_worker_payload_with_headers(monkeypatch):
    body = FakeBody([b"first", b"second"])
    rustfs_object = rustfs_service.RustfsObjectDB(id=42, object_key="object-42")

    def fake_get_object(obj):
        assert obj is rustfs_object
        return {"Body": body, "ContentLength": 11}

    monkeypatch.setattr(file_service, "get_rustfs_object_file", fake_get_object)
    response = anyio.run(
        rustfs_service.stream_rustfs_object,
        rustfs_object,
        "отчет.pdf",
        "attachment",
        "application/pdf",
    )
    body_iterator = response.body_iterator

    assert isinstance(response, StreamingResponse)
    assert response.media_type == "application/pdf"
    assert response.headers["content-disposition"].startswith(
        "attachment; filename*=UTF-8''"
    )
    assert response.headers["content-length"] == "11"

    async def collect_body():
        chunks = []
        async for chunk in body_iterator:
            chunks.append(chunk)
        return chunks

    assert anyio.run(collect_body) == [b"first", b"second"]
    assert body.closed is True


def test_queue_not_extracted_objects_skips_failed_message_and_keeps_success(
    monkeypatch,
):
    engine = create_engine("sqlite://")
    session_factory = sessionmaker(bind=engine)
    SessionLocal = session_factory()
    Base.metadata.create_all(engine)
    SessionLocal.add_all(
        [
            rustfs_service.RustfsObjectDB(
                object_key="bad", bucket="bucket", extension="txt", size=1
            ),
            rustfs_service.RustfsObjectDB(
                object_key="good", bucket="bucket", extension="pdf", size=2
            ),
        ]
    )
    SessionLocal.commit()
    messages = []

    def fake_produce(topic, payload):
        messages.append((topic, payload))
        if payload["extension"] == "txt":
            raise RuntimeError("broker unavailable")

    monkeypatch.setattr(rustfs_service.kafka_service, "produce", fake_produce)
    monkeypatch.setattr(
        rustfs_service.kafka_service.settings,
        "KAFKA_FTRS_TASKS_TOPIC",
        "features.tasks",
    )
    monkeypatch.setattr(rustfs_service, "SessionLocal", SessionLocal)

    queued = rustfs_service.queue_not_extracted_objects(SessionLocal)
    SessionLocal.expire_all()
    objects = (
        SessionLocal.query(rustfs_service.RustfsObjectDB)
        .order_by(rustfs_service.RustfsObjectDB.id)
        .all()
    )

    assert queued == 1
    assert messages == [
        (
            "features.tasks",
            {"rustfs_object_id": objects[1].id, "extension": "pdf"},
        ),
        (
            "features.tasks",
            {"rustfs_object_id": objects[0].id, "extension": "txt"},
        ),
    ]
    assert objects[0].status == FileStatus.NOT_EXTRACTED
    assert objects[1].status == FileStatus.QUEUED


def test_fetch_distribution_entities_returns_selected_order_skills_and_owner(
    monkeypatch,
):
    engine = create_engine("sqlite://")
    session_factory = sessionmaker(bind=engine)
    db = session_factory()
    Base.metadata.create_all(engine)

    teacher = UserDB(
        fullname="Петрова Анна",
        email="teacher@example.test",
        hashed_password="hashed",
        skills_set={"Python": 0.8},
    )
    owner = UserDB(
        fullname="Иванов Иван",
        email="owner@example.test",
        hashed_password="hashed",
        skills_set={},
    )
    db.add_all([teacher, owner])
    db.flush()
    project = ProjectDB(
        user_id=owner.id,
        name="Проект анализа",
        description="Описание",
        constraints_set={"team_size": 2},
        skills_set={"SQL": 0.7},
    )
    student = StudentDB(fullname="Сидоров Петр", skills_set={"ML": 0.9})
    db.add_all([project, student])
    db.flush()

    distribution = DistributionDB(
        user_id=owner.id,
        name="Распределение",
        selected_project_ids=[project.id],
        selected_student_ids=[student.id],
        selected_teacher_ids=[teacher.id],
        settings_set={"algorithm": "matching-v6"},
    )
    db.add(distribution)
    db.commit()

    entities = fetch_distribution_entities(db, distribution.id)

    assert entities["students"] == [
        {"id": student.id, "name": "Сидоров Петр", "skills_set": {"ML": 0.9}}
    ]
    assert entities["teachers"] == [
        {"id": teacher.id, "name": "Петрова Анна", "skills_set": {"Python": 0.8}}
    ]
    assert entities["projects"][0]["id"] == project.id
    assert entities["projects"][0]["skills_set"] == {"SQL": 0.7}
    assert entities["projects"][0]["constraints_set"] == {"team_size": 2}
    assert entities["projects"][0]["owner_name"] == "Иванов Иван"
    assert entities["settings"] == {"algorithm": "matching-v6"}


def test_run_distribution_sends_task_and_marks_queued(monkeypatch):
    engine = create_engine("sqlite://")
    session_factory = sessionmaker(bind=engine)
    db = session_factory()
    Base.metadata.create_all(engine)

    user = UserDB(
        fullname="Администратор",
        email="admin@example.test",
        hashed_password="hashed",
    )
    db.add(user)
    db.flush()
    distribution = DistributionDB(
        user_id=user.id,
        name="Запуск",
        selected_project_ids=[1],
        selected_student_ids=[2],
        selected_teacher_ids=[3],
    )
    db.add(distribution)
    db.commit()
    db.refresh(distribution)

    messages = []

    def fake_produce(topic, payload):
        messages.append((topic, payload))

    monkeypatch.setattr(kafka, "produce", fake_produce)
    monkeypatch.setattr(kafka.settings, "KAFKA_DIST_TASKS_TOPIC", "distribution.tasks")

    result = run_distribution(db, distribution.id, user.id)

    assert result.status == DistributionStatus.QUEUED
    assert messages == [
        (
            "distribution.tasks",
            {
                "distribution_id": distribution.id,
                "selected_student_ids": [2],
                "selected_teacher_ids": [3],
                "selected_project_ids": [1],
            },
        )
    ]


def test_apply_distribution_result_updates_result_set_status_and_model_version(
    monkeypatch,
):
    engine = create_engine("sqlite://")
    session_factory = sessionmaker(bind=engine)
    db = session_factory()
    Base.metadata.create_all(engine)

    user = UserDB(
        fullname="Администратор",
        email="admin@example.test",
        hashed_password="hashed",
    )
    db.add(user)
    db.flush()
    distribution = DistributionDB(
        user_id=user.id,
        name="Распределение",
        selected_project_ids=[],
        selected_student_ids=[],
        selected_teacher_ids=[],
    )
    db.add(distribution)
    db.commit()
    db.refresh(distribution)
    distribution_id = distribution.id

    monkeypatch.setattr(distribution_service, "SessionLocal", session_factory)

    assert (
        apply_distribution_result(
            {
                "distribution_id": distribution_id,
                "status": "distributed",
                "result_set": {"assignments": [{"student_id": 1, "project_id": 2}]},
                "model_version": "v6",
            }
        )
        is True
    )

    verify_db = session_factory()
    stored = verify_db.get(DistributionDB, distribution_id)
    assert stored.status == DistributionStatus.DISTRIBUTED
    assert stored.result_set == {"assignments": [{"student_id": 1, "project_id": 2}]}
    assert stored.model_version == "v6"
    verify_db.close()
