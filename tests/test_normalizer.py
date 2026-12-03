import pytest
from app.text_normalizer import normalize_text


@pytest.mark.parametrize("raw, expected", [
    ("окно метр двадцать на метр сорок", "окно 1200 мм на 1400 мм"),
    ("метр двадцать пять на метр", "1250 мм на 1000 мм"),
    ("полтора метра на метр", "1500 мм на 1000 мм"),
    ("1,3 на 1,1 метра", "1,3 на 1,1 метра"),      # не трогаем
    ("120 на 100 см", "120 на 100 см"),             # не трогаем
    ("шириной 1 метр", "шириной 1 метр"),           # не трогаем
])
def test_normalize(raw, expected):
    assert normalize_text(raw) == expected
