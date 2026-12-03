import pytest

from app import db
from app.schemas import WindowItem
from data.seed import seed


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    seed()
    c = db.get_connection()
    yield c
    c.close()


@pytest.fixture
def make_item():
    def _make(**kw):
        base = dict(product_type="window", width_mm=1200, height_mm=1000,
                    sashes=2, opening="tilt_turn", color="white", quantity=1)
        base.update(kw)
        return WindowItem(**base)
    return _make
