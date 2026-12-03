import json
import time
from pathlib import Path

from app.extractor import extract_order

CASES = Path(__file__).resolve().parent.parent / "tests" / "cases.jsonl"

for i, line in enumerate(CASES.read_text(encoding="utf-8").splitlines(), 1):
    case = json.loads(line)
    start = time.time()
    try:
        result = extract_order(case["text"]).model_dump()
        status = ""
    except Exception as e:
        result, status = None, f"ОШИБКА: {e}"
    print(f"\n#{i} ({time.time() - start:.1f} с) {case['text']}")
    print("  ожидали:", json.dumps(case["expected"], ensure_ascii=False))
    print("  получили:", json.dumps(result, ensure_ascii=False) if result else status)
