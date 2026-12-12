from app.services import masking
from app.services.masking import (
    display_filename,
    display_person_name,
    display_person_names,
    mask_filename,
    mask_person_names,
    mask_words,
)


def test_mask_filename_masks_each_word_and_keeps_extension():
    assert mask_filename("Иванов Иван.pdf") == "И***** И***.pdf"


def test_mask_filename_single_character():
    assert mask_filename("a") == "a"


def test_mask_filename_empty_string():
    assert mask_filename("") == ""


def test_mask_filename_without_extension():
    assert mask_filename("report final") == "r***** f****"


def test_mask_filename_keeps_extension_open():
    masked = mask_filename("report.docx")
    assert masked == "r*****.docx"


def test_display_filename_masks_when_enabled(monkeypatch):
    monkeypatch.setattr(masking, "MASK_FILENAMES", True)
    assert display_filename("report.pdf") == "r*****.pdf"


def test_display_filename_returns_original_when_disabled(monkeypatch):
    monkeypatch.setattr(masking, "MASK_FILENAMES", False)
    assert display_filename("report.pdf") == "report.pdf"


def test_mask_words_masks_each_word():
    assert mask_words("Иванов Иван Иванович") == "И***** И*** И*******"


def test_mask_words_keeps_single_character_words():
    assert mask_words("А Б") == "А Б"


def test_display_person_name_masks_when_enabled(monkeypatch):
    monkeypatch.setattr(masking, "MASK_NAMES", True)
    assert display_person_name("Петров Петр") == "П***** П***"


def test_display_person_name_returns_original_when_disabled(monkeypatch):
    monkeypatch.setattr(masking, "MASK_NAMES", False)
    assert display_person_name("Петров Петр") == "Петров Петр"


def test_display_person_name_none():
    assert display_person_name(None) is None


def test_display_person_names_masks_list():
    assert display_person_names(["Иванов Иван", "Петров Петр"]) == [
        "И***** И***",
        "П***** П***",
    ]


def test_mask_person_names_masks_nested_fullnames():
    data = {
        "teacher_name": "Иванов Иван",
        "projects": [
            {
                "project_id": 1,
                "name": "Проект",
                "variants": [
                    {
                        "students": [
                            {"student_id": 5, "name": "Петров Петр", "skills": {}}
                        ]
                    }
                ],
            }
        ],
        "unassigned_students": [{"student_id": 7, "fullname": "Сидоров Сидор"}],
    }
    masked = mask_person_names(data)
    assert masked["teacher_name"] == "И***** И***"
    assert masked["projects"][0]["name"] == "Проект"
    assert masked["projects"][0]["variants"][0]["students"][0]["name"] == "П***** П***"
    assert masked["unassigned_students"][0]["fullname"] == "С****** С****"


def test_mask_person_names_disabled_returns_original(monkeypatch):
    monkeypatch.setattr(masking, "MASK_NAMES", False)
    data = {"teacher_name": "Иванов Иван"}
    assert mask_person_names(data) == data
