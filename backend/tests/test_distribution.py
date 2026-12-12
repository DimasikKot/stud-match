from datetime import datetime
from types import SimpleNamespace

from app.api.v1.routers.distributions import DistributionListItemResponse
from app.core.db import DistributionStatus
from app.services.distribution import (
    _filter_bound_project_teachers,
    _unique_ids,
    normalize_distribution_settings,
)


def test_unique_ids_preserves_order_and_dedupes():
    assert _unique_ids([3, 1, 3, 2, 1]) == [3, 1, 2]
    assert _unique_ids([]) == []


def test_normalize_distribution_settings_defaults():
    assert normalize_distribution_settings(None) == {
        "cover_all_students": False,
        "cover_all_teachers": False,
        "noise_scale": 0.1,
        "seed": None,
        "max_projects_per_teacher": 1,
        "algorithm": "matching-v6",
        "unbound_project_ids": [],
        "bound_project_teacher_ids": {},
    }
    assert normalize_distribution_settings("bad") == normalize_distribution_settings(
        None
    )


def test_normalize_distribution_settings_values():
    settings = normalize_distribution_settings(
        {
            "cover_all_students": True,
            "cover_all_teachers": 1,
            "noise_scale": 0.25,
            "seed": "12",
            "max_projects_per_teacher": 3,
            "algorithm": "matching-v4",
        }
    )
    assert settings["cover_all_students"] is True
    assert settings["cover_all_teachers"] is False
    assert settings["noise_scale"] == 0.25
    assert settings["seed"] == 12
    assert settings["max_projects_per_teacher"] == 3
    assert settings["algorithm"] == "matching-v4"


def test_normalize_distribution_settings_invalid():
    settings = normalize_distribution_settings(
        {
            "noise_scale": -1,
            "seed": True,
            "max_projects_per_teacher": "x",
        }
    )
    assert settings["noise_scale"] == 0.1
    assert settings["seed"] is None
    assert settings["max_projects_per_teacher"] == 1
    assert (
        normalize_distribution_settings({"algorithm": "unknown"})["algorithm"]
        == "matching-v6"
    )
    assert (
        normalize_distribution_settings(
            {"noise_scale": "nan", "max_projects_per_teacher": 0}
        )["max_projects_per_teacher"]
        == 1
    )


def test_normalize_distribution_settings_unbound_project_ids():
    settings = normalize_distribution_settings(
        {"unbound_project_ids": [1, "2", 2, True, "x", -1, 3.0]}
    )
    assert settings["unbound_project_ids"] == [1, 2, 3]
    assert (
        normalize_distribution_settings({"unbound_project_ids": "x"})[
            "unbound_project_ids"
        ]
        == []
    )


def test_normalize_distribution_settings_bound_project_teacher_ids():
    settings = normalize_distribution_settings(
        {
            "bound_project_teacher_ids": {
                "1": 10,
                2: "20",
                "bad": 5,
                3: "x",
                True: 1,
                4: True,
                -1: 2,
            }
        }
    )
    assert settings["bound_project_teacher_ids"] == {1: 10, 2: 20}
    assert (
        normalize_distribution_settings({"bound_project_teacher_ids": "x"})[
            "bound_project_teacher_ids"
        ]
        == {}
    )


def test_filter_bound_project_teachers_keeps_selected():
    settings = normalize_distribution_settings(
        {"bound_project_teacher_ids": {1: 10, 2: 20, 3: 10}}
    )
    filtered = _filter_bound_project_teachers(settings, [1, 2], [10])
    assert filtered["bound_project_teacher_ids"] == {1: 10}


def test_filter_bound_project_teachers_empty_bindings():
    settings = normalize_distribution_settings(None)
    assert _filter_bound_project_teachers(settings, [1], [2]) is settings


def test_distribution_list_item_counts_ids():
    distribution = SimpleNamespace(
        id=1,
        name="test",
        status=DistributionStatus.NOT_STARTED,
        selected_project_ids=[1, 2],
        selected_student_ids=[3],
        selected_teacher_ids=[],
        updated_at=datetime(2026, 1, 1),
    )
    item = DistributionListItemResponse.model_validate(distribution)
    assert item.project_count == 2
    assert item.student_count == 1
    assert item.teacher_count == 0
    assert item.model_dump() == {
        "id": 1,
        "name": "test",
        "status": DistributionStatus.NOT_STARTED,
        "student_count": 1,
        "project_count": 2,
        "teacher_count": 0,
        "updated_at": datetime(2026, 1, 1),
    }
