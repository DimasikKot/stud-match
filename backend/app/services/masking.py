from typing import Any

MASK_FILENAMES = True
MASK_NAMES = True


def mask_filename(filename: str) -> str:
    """Маскирует имя файла пословно, расширение остаётся открытым."""
    if not filename:
        return filename
    base, dot, extension = filename.rpartition(".")
    if not dot or not base:
        return mask_words(filename)
    return f"{mask_words(base)}.{extension}"


def display_filename(filename: str) -> str:
    """Возвращает имя файла для отображения в ответах API."""
    if MASK_FILENAMES:
        return mask_filename(filename)
    return filename


def mask_words(text: str) -> str:
    """Маскирует каждое слово: первая буква остаётся, остальное звёздочки."""
    return " ".join(
        word[0] + "*" * (len(word) - 1) if word else word for word in text.split()
    )


def display_person_name(name: str | None) -> str | None:
    """Возвращает ФИО для отображения в ответах API."""
    if name is None or not MASK_NAMES:
        return name
    return mask_words(name)


def display_person_names(names: list[str]) -> list[str]:
    """Маскирует список ФИО для отображения в ответах API."""
    return [display_person_name(name) for name in names]


_NAME_KEYS = {
    "fullname",
    "teacher_name",
    "student_name",
    "owner_name",
    "teacher_fullname",
    "student_fullname",
}

_PERSON_ID_KEYS = {"student_id", "teacher_id", "user_id"}


def mask_person_names(data: Any) -> Any:
    """Рекурсивно маскирует ФИО внутри произвольной структуры (result_set)."""
    if isinstance(data, dict):
        is_person = bool(_PERSON_ID_KEYS & data.keys())
        return {
            key: (
                display_person_name(value)
                if isinstance(value, str)
                and (key in _NAME_KEYS or (key == "name" and is_person))
                else mask_person_names(value)
            )
            for key, value in data.items()
        }
    if isinstance(data, list):
        return [mask_person_names(item) for item in data]
    return data
