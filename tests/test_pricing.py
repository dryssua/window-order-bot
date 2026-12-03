import pytest
from app.pricing import calc_unit_price, calc_total, format_byn


def test_basic_price(conn, make_item):
    assert calc_unit_price(make_item(), conn) == 32600        # 326.00 BYN


def test_markups_and_single_sash(conn, make_item):
    item = make_item(sashes=1, opening="turn", color="golden_oak")
    assert calc_unit_price(item, conn, profile="profile_70") == 30932


def test_fixed_has_no_surcharge(conn, make_item):
    assert calc_unit_price(make_item(opening="fixed"), conn) == 21600


def test_total_uses_quantity(conn, make_item):
    assert calc_total([make_item(quantity=3)], conn) == 97800


def test_missing_data_raises(conn, make_item):
    with pytest.raises(ValueError):
        calc_unit_price(make_item(width_mm=None), conn)


def test_format_byn():
    assert format_byn(32600) == "326.00"
    assert format_byn(5) == "0.05"
