from app.schemas import OrderDraft
from app.validator import validate_draft, blocking


def draft(*items):
    return OrderDraft(items=list(items))


def test_valid_order(conn, make_item):
    assert validate_draft(draft(make_item()), conn) == []


def test_empty_order(conn):
    issues = validate_draft(draft(), conn)
    assert len(issues) == 1 and issues[0].kind == "missing"


def test_missing_fields(conn, make_item):
    issues = validate_draft(draft(make_item(width_mm=None, color=None)), conn)
    assert {i.field for i in issues} == {"width_mm", "color"}


def test_size_out_of_range(conn, make_item):
    issues = validate_draft(draft(make_item(width_mm=5000)), conn)
    assert any(i.field == "width_mm" and i.kind == "invalid" for i in issues)


def test_fixed_door_invalid(conn, make_item):
    item = make_item(product_type="door", width_mm=900, height_mm=2000,
                     sashes=1, opening="fixed")
    issues = validate_draft(draft(item), conn)
    assert any(i.field == "opening" and i.kind == "invalid" for i in issues)


def test_wide_tilt_turn_sash_invalid(conn, make_item):
    item = make_item(width_mm=1800, sashes=1, opening="tilt_turn")
    issues = validate_draft(draft(item), conn)
    assert any(i.field == "sashes" and i.kind == "invalid" for i in issues)


def test_number_not_in_text_is_flagged(conn, make_item):
    item = make_item(width_mm=2000, height_mm=1400, sashes=3)
    issues = validate_draft(draft(item), conn, source_text="окно 1200 мм на 1400 мм")
    size_checks = [i.field for i in issues
                   if i.kind == "check" and i.field in ("width_mm", "height_mm")]
    assert size_checks == ["width_mm"]
    assert blocking(issues) == []


def test_sizes_in_cm_and_meters_are_found(conn, make_item):
    ok1 = validate_draft(draft(make_item()), conn,
                         source_text="окно 120х100 см, белое, поворотно-откидное")
    ok2 = validate_draft(draft(make_item(width_mm=1300, height_mm=1100)), conn,
                         source_text="размер 1,3 на 1,1 метра, белое, поворотно-откидное")
    assert ok1 == [] and ok2 == []

def test_tilt_word_in_text_but_turn_recorded(conn, make_item):
        item = make_item(opening="turn")
        issues = validate_draft(draft(item), conn,
            source_text="окно 1200 мм на 1000 мм, поворотно-откидное, белое")
        assert any(i.field == "opening" and i.kind == "check" for i in issues)


def test_mixed_openings_not_flagged(conn, make_item):
    items = [make_item(opening="turn"), make_item(opening="tilt_turn")]
    issues = validate_draft(draft(*items), conn,
        source_text="1200 мм на 1000 мм поворотное и 1200 мм на 1000 мм поворотно-откидное, белые")
    assert not any(i.field == "opening" for i in issues)


def test_color_not_in_text_is_flagged(conn, make_item):
    issues = validate_draft(draft(make_item(color="golden_oak")), conn,
        source_text="окно 1200 мм на 1000 мм, поворотно-откидное, цвет красный")
    assert any(i.field == "color" and i.kind == "check" for i in issues)
