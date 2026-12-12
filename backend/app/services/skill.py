import math
from typing import Any

from app.core.db import ProjectDB, SkillDB, StudentDB, UserDB
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, load_only


def fetch_skills(db: Session) -> list[SkillDB]:
    return db.query(SkillDB).order_by(SkillDB.name).all()


def create_skill(db: Session, name: str) -> SkillDB:
    name: str | None = _normalized_skill_name(name)
    if name is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Некорректное название навыка",
        )
    existing = db.query(SkillDB.id).filter(SkillDB.name.ilike(name)).first() is not None
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Навык с таким названием уже существует",
        )

    skill_db = SkillDB(name=name)
    db.add(skill_db)
    db.commit()
    db.refresh(skill_db)
    return skill_db


def delete_skill(db: Session, skill_id: int) -> None:
    skill_db = db.query(SkillDB).filter(SkillDB.id == skill_id).first()
    if skill_db is None:
        raise HTTPException(status_code=404, detail="Навык не найден")
    db.delete(skill_db)
    db.commit()


_SKILL_NAME_TRANSLATION = str.maketrans(
    {**{sym: " " for sym in "-=_"}, **{str(digit): " " for digit in range(10)}}
)
_SKILL_EDGE_CHARS = ",;:!?()[]{}<>\"'«»“”…*_"

_SKILL_STOP_WORDS = frozenset(
    {
        "навык",
        "skill",
        "использование",
        "dev",
        "development",
        "developer",
        "фреймворк",
        "framework",
        "library",
        "язык",
        "система",
        "code",
        "программирования",
    }
)

_SKILL_REJECT_WORDS = frozenset(
    {
        "integration",
        "поддержка",
        "score",
        "оптимизатор",
        "project",
        "selection",
        "select",
        "решение",
        "вспомогательные",
        "редактор",
        "актуализация",
        "дистанционное",
        "создание",
        "компонент",
        "компоненты",
        "component",
        "components",
        "адаптация",
        "руководство",
        "руководитель",
        "опциональное",
        "опциональная",
        "взаимодействие",
        "описание",
        "опрос",
        "ориентация",
        "оповещение",
        "подготовка",
        "проектирование",
        "оптимизация",
        "функция",
        "саморазвитие",
        "введение",
        "заключение",
        "реализация",
        "организация",
        "организатор",
        "разработка",
        "разделение",
        "metrika",
        "метрика",
        "ответственность",
        "ответственный",
        "оценка",
        "модуль",
        "методы",
        "настройка",
        "поиск",
        "поиска",
        "стандарты",
        "стандартизация",
        "стандарт",
        "подбор",
        "получение",
        "архив",
        "архивирование",
        "предсказание",
        "представление",
        "проверка",
        "подробный",
        "формирование",
        "представлять",
        "работа",
        "подключение",
        "модули",
        "лекции",
        "лекция",
        "интеграция",
        "изучение",
        "изменение",
        "знание",
        "требование",
        "требования",
        "тестирование",
        "администрирование",
        "админ",
        "admin",
        "алгоритмы",
        "выполнение",
        "выделение",
        "metadata",
        "метаданные",
        "software",
        "софт",
        "topic",
        "тема",
        "user",
        "пользователь",
        "attention",
        "внимание",
        "reshenie",
        "аrxiv",
        "алгоритм",
        "algorithm",
        "алгоритмов",
        "algorithmus",
        "основныезадачи",
        "постановка",
        "мониторинг",
        "security",
        "audit",
    }
)


def _skill_word_matches(token: str, word: str) -> bool:
    if len(word) < 4:
        return token == word
    return token[:4] == word[:4]


def _normalized_skill_name(raw_name: Any) -> str | None:
    if not isinstance(raw_name, str):
        return None
    text = raw_name.translate(_SKILL_NAME_TRANSLATION).replace("/", " и ")
    words = [w.strip(_SKILL_EDGE_CHARS).rstrip(".") for w in text.split()]
    words = [w for w in words if w]
    lowered = [w.lower() for w in words]

    if any(
        _skill_word_matches(token, reject_word)
        for token in lowered
        for reject_word in _SKILL_REJECT_WORDS
    ):
        return None

    kept = [
        word
        for word, lowered_word in zip(words, lowered)
        if not any(
            _skill_word_matches(lowered_word, stop_word)
            for stop_word in _SKILL_STOP_WORDS
        )
    ]
    name = " ".join(kept)[:64].strip()
    return name or None


def _bounded_float(raw_value: Any) -> float | None:
    if isinstance(raw_value, bool):
        return None
    if isinstance(raw_value, str):
        try:
            raw_value = float(raw_value)
        except ValueError:
            return None
    if not isinstance(raw_value, (int, float)):
        return None

    value = float(raw_value)
    if not math.isfinite(value):
        return None
    return min(1.0, max(0.0, value))


def _skill_value(raw_value: Any) -> float | None:
    confidence = 1.0
    if isinstance(raw_value, dict):
        confidence_value = _bounded_float(raw_value.get("confidence", 1.0))
        raw_value = raw_value.get("value")
        if confidence_value is None:
            return None
        confidence = confidence_value

    value = _bounded_float(raw_value)
    if value is None:
        return None
    return round(value * (confidence**2), 2)


def _normalized_skills_set(skills_set: Any) -> dict[str, Any]:
    """Нормализует имена навыков в skills_set.

    Дубликаты после нормализации объединяются: сохраняется значение
    с наибольшим уровнем."""
    if not isinstance(skills_set, dict):
        return {}

    result: dict[str, Any] = {}
    display_names: dict[str, str] = {}
    levels: dict[str, float] = {}
    for raw_name, raw_level in skills_set.items():
        if not isinstance(raw_name, str):
            continue
        name = _normalized_skill_name(raw_name)
        if name is None:
            continue
        key = name.lower()
        level = _skill_value(raw_level)
        if key in display_names:
            if level is not None and level > levels[key]:
                del result[display_names[key]]
                display_names[key] = name
                result[name] = raw_level
                levels[key] = level
            continue
        display_names[key] = name
        result[name] = raw_level
        levels[key] = level if level is not None else -1.0

    return result


def _student_skill_names(db: Session) -> tuple[int, set[str]]:
    students = (
        db.query(StudentDB).options(load_only(StudentDB.id, StudentDB.skills_set)).all()
    )
    names: set[str] = set()

    for student in students:
        skills_set = student.skills_set
        if not isinstance(skills_set, dict):
            continue
        for raw_name in skills_set:
            name = _normalized_skill_name(raw_name)
            if name is not None:
                names.add(name.lower())

    return len(students), names


def register_skills(db: Session, skills_set: Any) -> int:
    """Добавляет в таблицу skills навыки из skills_set, которых там ещё нет.
    Сравнение имён без учёта регистра."""
    if not isinstance(skills_set, dict):
        return 0

    existing: set[str] = set()
    for (raw_name,) in db.query(SkillDB.name).all():
        normalized = _normalized_skill_name(raw_name)
        if normalized is not None:
            existing.add(normalized.lower())

    added = 0
    for raw_name in skills_set:
        name = _normalized_skill_name(raw_name)
        if name is None or name.lower() in existing:
            continue
        db.add(SkillDB(name=name))
        existing.add(name.lower())
        added += 1

    if added:
        db.flush()

    return added


def sync_skills_with_students(db: Session) -> dict[str, Any]:
    students_normalized = 0
    for student in (
        db.query(StudentDB).options(load_only(StudentDB.id, StudentDB.skills_set)).all()
    ):
        normalized = _normalized_skills_set(student.skills_set)
        if normalized != student.skills_set:
            student.skills_set = normalized
            students_normalized += 1

    students_count, actual_names = _student_skill_names(db)
    deleted_names: list[str] = []
    seen_names: set[str] = set()

    for skill in db.query(SkillDB).order_by(SkillDB.id).all():
        name = _normalized_skill_name(skill.name)
        key = name.lower() if name is not None else None
        if key is None or key not in actual_names or key in seen_names:
            deleted_names.append(skill.name)
            db.delete(skill)
            continue
        seen_names.add(key)
        if skill.name != name:
            skill.name = name

    teachers_normalized = 0
    for user in db.query(UserDB).options(load_only(UserDB.id, UserDB.skills_set)).all():
        normalized = _normalized_skills_set(user.skills_set)
        if normalized != user.skills_set:
            user.skills_set = normalized
            teachers_normalized += 1

    projects_normalized = 0
    for project in (
        db.query(ProjectDB).options(load_only(ProjectDB.id, ProjectDB.skills_set)).all()
    ):
        normalized = _normalized_skills_set(project.skills_set)
        if normalized != project.skills_set:
            project.skills_set = normalized
            projects_normalized += 1

    db.commit()
    return {
        "students_count": students_count,
        "students_normalized": students_normalized,
        "skills_count": len(actual_names),
        "deleted_count": len(deleted_names),
        "deleted_skills": sorted(deleted_names),
        "teachers_normalized": teachers_normalized,
        "projects_normalized": projects_normalized,
    }
