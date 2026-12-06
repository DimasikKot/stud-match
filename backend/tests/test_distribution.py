from app.services.distribution import _unique_ids


def test_unique_ids_preserves_order_and_dedupes():
    assert _unique_ids([3, 1, 3, 2, 1]) == [3, 1, 2]
    assert _unique_ids([]) == []
