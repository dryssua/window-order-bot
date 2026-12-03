from typing import Literal, Optional
from pydantic import BaseModel, Field

# Коды должны совпадать с каталогом из data/seed.py
ProductType = Literal["window", "balcony_door", "door"]
OpeningType = Literal["fixed", "turn", "tilt_turn"]
ColorCode = Literal["white", "golden_oak", "anthracite", "brown"]


def to_mm(value) -> Optional[float]:
    """Приводит размер к миллиметрам.

    Клиенты пишут в разных единицах: 1.2 (метры), 120 (сантиметры), 1200 (мм).
    Допустимые размеры в каталоге: 400-3000 мм, то есть 40-300 см,
    поэтому диапазоны не пересекаются.
    """
    if value is None:
        return None
    if isinstance(value, str):
        value = float(value.replace(",", ".").strip())
    if value < 10:        # метры
        return round(value * 1000)
    if value < 400:       # сантиметры
        return round(value * 10)
    return round(value)   # миллиметры


class WindowItem(BaseModel):
    product_type: ProductType = Field(description="Тип изделия")
    # float, чтобы модель могла написать 1.2 (метра), а не округлила до 1
    width_mm: Optional[float] = Field(None, description="Ширина, как указал клиент")
    height_mm: Optional[float] = Field(None, description="Высота, как указал клиент")
    sashes: Optional[int] = Field(None, description="Количество створок")
    opening: Optional[OpeningType] = Field(None, description="Тип открывания")
    color: Optional[ColorCode] = Field(None, description="Цвет")
    quantity: int = Field(1, description="Сколько штук таких изделий")

class OrderDraft(BaseModel):
    items: list[WindowItem] = Field(
        default_factory=list,
        description="Позиции заказа. Пустой список, если заказа в сообщении нет.",
    )
    delivery_address: Optional[str] = None
    delivery_date: Optional[str] = Field(
        None, description="Дата доставки так, как её написал клиент"
    )
def normalize_sizes(draft: OrderDraft) -> OrderDraft:
    """Переводит размеры в мм. Вызывается один раз, сразу после ответа модели."""
    for item in draft.items:
        item.width_mm = to_mm(item.width_mm)
        item.height_mm = to_mm(item.height_mm)
    return draft
