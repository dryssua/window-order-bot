import json
from pathlib import Path

from app.db import get_connection
from app.extractor import extract_order
from app.pricing import calc_total, format_byn
from app.text_normalizer import normalize_text
from app.validator import blocking, validate_draft

CASES = Path(__file__).resolve().parent.parent / "tests" / "cases.jsonl"

conn = get_connection()
for i, line in enumerate(CASES.read_text(encoding="utf-8").splitlines(), 1):
    case = json.loads(line)
    draft = extract_order(case["text"])
    print(f"\n#{i} {case['text']}")
    print("  разобрано:", json.dumps(draft.model_dump(), ensure_ascii=False))
    issues = validate_draft(draft, conn, source_text=normalize_text(case["text"]))

    for issue in issues:
        print(f"  [{issue.kind}] {issue.message}")
    if not blocking(issues):
        print(f"  Итого: {format_byn(calc_total(draft.items, conn))} BYN")
