from pydantic import ValidationError

from app.llm import chat
from app.schemas import OrderDraft, normalize_sizes
from app.text_normalizer import normalize_text

SYSTEM = """Ты помощник производителя окон. Из сообщения клиента извлеки заказ и верни ТОЛЬКО JSON.

Правила:
- Записывай только то, что клиент написал явно. Если параметра нет, ставь null. Ничего не придумывай.
- Если клиент просто спрашивает или заказа нет, верни "items": [].
- Размеры записывай числом так, как написал клиент (без единиц). Ширина идёт первой, высота второй: "120 на 100" означает ширина 120, высота 100.
- Если в сообщении несколько разных изделий, делай отдельную позицию на каждое.
- quantity: сколько штук. Если не указано, 1.
- sashes: число створок ("двустворчатое" = 2, "одностворчатое" = 1).
- Адрес записывай полностью, вместе с городом, как написал клиент.

Типы изделий: window (окно), balcony_door (балконная дверь), door (входная дверь).
Открывание: fixed (глухое), turn (поворотное), tilt_turn (поворотно-откидное).
Цвета: white (белый), golden_oak (золотой дуб), anthracite (антрацит), brown (коричневый).

Примеры:

Сообщение: "Привет, надо 4 окна 1100 на 900, одностворчатые, поворотные, коричневые. Доставка в Гомель, ул. Советская 3, в понедельник"
JSON: {"items":[{"product_type":"window","width_mm":1100,"height_mm":900,"sashes":1,"opening":"turn","color":"brown","quantity":4}],"delivery_address":"Гомель, ул. Советская 3","delivery_date":"в понедельник"}

Сообщение: "Хочу заказать пару окон 1000х1300, поворотно-откидных, цвет антрацит"
JSON: {"items":[{"product_type":"window","width_mm":1000,"height_mm":1300,"sashes":null,"opening":"tilt_turn","color":"anthracite","quantity":2}],"delivery_address":null,"delivery_date":null}

Сообщение: "Принимаете ли вы заказы из других городов?"
JSON: {"items":[],"delivery_address":null,"delivery_date":null}
"""


def extract_order(text: str, retries: int = 1) -> OrderDraft:
    text  = normalize_text(text)
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": text},
    ]
    last_error = None
    for _ in range(retries + 1):
        raw = chat(messages, json_schema=OrderDraft.model_json_schema())
        try:
            return normalize_sizes(OrderDraft.model_validate_json(raw))
        except ValidationError as e:
            last_error = e
            messages.append({"role": "assistant", "content": raw})
            messages.append({
                "role": "user",
                "content": f"JSON не прошёл проверку: {e}. Исправь и верни только JSON.",
            })
    raise last_error
