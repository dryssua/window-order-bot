import pytest
from app.schemas import OrderDraft, WindowItem, normalize_sizes, to_mm

@pytest.mark.parametrize("raw, expected", [
    (1.2, 1200),
    (1.45, 1450),
    ("1,3", 1300),
    (120, 1200),
    (90, 900),
    (1200, 1200),
    (2100, 2100),
    (None, None),
])
def test_to_mm(raw, expected):
    assert to_mm(raw) == expected


# def test_item_normalizes_sizes():
#     item = WindowItem(product_type="window", width_mm=120, height_mm=1.0)
#     assert item.width_mm == 1200
#     assert item.height_mm == 1000
#

def test_normalize_sizes():
    draft = OrderDraft(items=[WindowItem(product_type="window", width_mm=120, height_mm=1.0)])
    normalize_sizes(draft)
    assert draft.items[0].width_mm == 1200
    assert draft.items[0].height_mm == 1000

def test_json_roundtrip_keeps_sizes():
    draft = OrderDraft(items=[WindowItem(product_type="window", width_mm=300, height_mm=1000)])
    again = OrderDraft.model_validate_json(draft.model_dump_json())
    assert again.items[0].width_mm == 300     # раньше стало бы 3000
