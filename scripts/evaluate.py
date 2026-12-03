"""Оценка качества извлечения заявок.

Запуск:
  python -m scripts.evaluate                                   # dev-набор
  python -m scripts.evaluate tests/cases_holdout.jsonl         # контрольный набор
  python -m scripts.evaluate tests/cases.jsonl tests/cases_holdout.jsonl
"""
import argparse
import itertools
import json
import re
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from app.config import LLM_MODEL
from app.db import get_connection
from app.extractor import extract_order
from app.text_normalizer import normalize_text
from app.validator import validate_draft

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "eval_results"

ITEM_FIELDS = ["product_type", "width_mm", "height_mm", "sashes",
               "opening", "color", "quantity"]
ORDER_FIELDS = ["delivery_address", "delivery_date"]
SIZE_FIELDS = ("width_mm", "height_mm")
SILENT_FIELDS = SIZE_FIELDS + ("opening", "color")

def norm(field, value):
    """Приводит значение к виду, пригодному для сравнения."""
    if value is None:
        return None
    if field in SIZE_FIELDS:
        return int(round(value))

    if isinstance(value, str):
        value = value.lower().replace("ё", "е").strip(" .,;")
        value = re.sub(r"\s+", " ", value)
        if field == "delivery_address":      # порядок частей адреса не важен
            return tuple(sorted(p.strip() for p in value.split(",")))
        return value
    return value


def classify(expected, got):
    if expected == got:
        return "ok"
    if expected is None:
        return "invented"   # модель выдумала то, чего клиент не говорил
    if got is None:
        return "missed"     # модель не нашла то, что клиент сказал
    return "wrong"          # нашла, но неверно


def best_alignment(exp_items, got_items):
    """Порядок позиций в ответе модели может отличаться от ожидаемого.
    Перебираем перестановки и берём ту, где совпадает больше полей."""
    best, best_score = None, -1
    for perm in itertools.permutations(range(len(got_items))):
        score = sum(
            exp[f] == got_items[g][f]
            for exp, g in zip(exp_items, perm) for f in ITEM_FIELDS
        )
        if score > best_score:
            best, best_score = perm, score
    return best


def evaluate_case(case, conn):
    text, expected = case["text"], case["expected"]
    start = time.time()
    try:
        draft = extract_order(text)
    except Exception as e:
        return {"text": text, "exact": False, "error": str(e)[:300],
                "seconds": round(time.time() - start, 1),
                "counts": {}, "problems": [], "silent": 0}
    seconds = round(time.time() - start, 1)

    exp_items = [{f: norm(f, i.get(f)) for f in ITEM_FIELDS}
                 for i in expected["items"]]
    got_items = [{f: norm(f, getattr(i, f)) for f in ITEM_FIELDS}
                 for i in draft.items]

    # Что заметил бы валидатор (пары "позиция, поле")
    issues = validate_draft(draft, conn, source_text=normalize_text(text))
    flagged = {(i.item_index, i.field) for i in issues}

    counts, problems, silent = Counter(), [], 0
    exact = True

    if len(exp_items) != len(got_items):
        exact = False
        problems.append(f"число позиций: ожидали {len(exp_items)}, "
                        f"получили {len(got_items)}")
    else:
        for pos, g in enumerate(best_alignment(exp_items, got_items)):
            for f in ITEM_FIELDS:
                e_val, g_val = exp_items[pos][f], got_items[g][f]
                outcome = classify(e_val, g_val)
                counts[f"{f}:{outcome}"] += 1
                if outcome == "ok":
                    continue
                exact = False
                problems.append(f"позиция {pos + 1}, {f}: ожидали {e_val!r}, "
                                f"получили {g_val!r} ({outcome})")
                if (outcome in ("wrong", "invented") and f in SILENT_FIELDS
                        and (g, f) not in flagged):
                    silent += 1
                    problems.append("  ^ ТИХАЯ ОШИБКА: проверки её не заметили")

    for f in ORDER_FIELDS:
        e_val, g_val = norm(f, expected.get(f)), norm(f, getattr(draft, f))
        outcome = classify(e_val, g_val)
        counts[f"{f}:{outcome}"] += 1
        if outcome != "ok":
            exact = False
            problems.append(f"{f}: ожидали {e_val!r}, получили {g_val!r} ({outcome})")

    return {"text": text, "exact": exact, "error": None, "seconds": seconds,
            "counts": dict(counts), "problems": problems, "silent": silent}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*", help="jsonl-файлы с заявками")
    args = parser.parse_args()
    paths = [Path(p) for p in args.files] or [ROOT / "tests" / "cases.jsonl"]

    cases = [json.loads(line)
             for p in paths
             for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]

    conn = get_connection()
    results = []
    for n, case in enumerate(cases, 1):
        print(f"\r{n}/{len(cases)}", end="", flush=True)
        results.append(evaluate_case(case, conn))
    conn.close()
    print()

    total = Counter()
    for r in results:
        total.update(r["counts"])
    n = len(results)
    exact = sum(r["exact"] for r in results)
    errors = sum(1 for r in results if r["error"])
    silent = sum(r["silent"] for r in results)
    avg_time = sum(r["seconds"] for r in results) / n

    print(f"\nМодель: {LLM_MODEL}")
    print(f"Заявок: {n}")
    print(f"Разобрано полностью верно: {exact}/{n} ({exact / n:.0%})")
    print(f"Ошибок вызова модели: {errors}")
    print(f"Тихих ошибок (размеры, открывание, цвет): {silent}")
    print(f"Среднее время: {avg_time:.1f} с\n")

    print(f"{'поле':<18}{'верно':>9}{'выдумано':>10}{'пропущено':>11}{'неверно':>9}")
    for f in ITEM_FIELDS + ORDER_FIELDS:
        ok = total[f"{f}:ok"]
        inv = total[f"{f}:invented"]
        mis = total[f"{f}:missed"]
        wr = total[f"{f}:wrong"]
        print(f"{f:<18}{f'{ok}/{ok + inv + mis + wr}':>9}{inv:>10}{mis:>11}{wr:>9}")

    failed = [r for r in results if not r["exact"]]
    if failed:
        print("\n--- Заявки с ошибками ---")
        for r in failed:
            print(f"\n• {r['text']}")
            if r["error"]:
                print(f"  ОШИБКА ВЫЗОВА: {r['error']}")
            for p in r["problems"]:
                print(f"  {p}")

    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_model = re.sub(r"[^\w.-]", "_", LLM_MODEL)
    out = RESULTS_DIR / f"{safe_model}_{stamp}.json"
    out.write_text(json.dumps({
        "model": LLM_MODEL,
        "files": [p.name for p in paths],
        "summary": {"cases": n, "exact": exact, "errors": errors,
                    "silent_errors": silent, "avg_seconds": round(avg_time, 1)},
        "field_counts": dict(total),
        "results": results,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nОтчёт сохранён: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
