"""Run the tiny eval set through the real /enrich endpoint."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from src.main import app  # noqa: E402


def main() -> int:
    os.environ.setdefault("LLM_STUB", "0")
    os.environ.setdefault("LLM_ENABLED", "true")
    cases_path = ROOT / "evals" / "cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    client = TestClient(app)

    passed = 0
    failures = []
    for case in cases:
        response = client.post("/enrich", json=case["input"])
        body = response.json()
        actual = body.get("category") if response.status_code == 200 else f"HTTP {response.status_code}"
        ok = response.status_code == 200 and actual == case["expected_category"]
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {case['id']}: expected={case['expected_category']} actual={actual}")
        if ok:
            passed += 1
        else:
            failures.append(
                {
                    "id": case["id"],
                    "expected": case["expected_category"],
                    "actual": actual,
                    "response": body,
                }
            )

    total = len(cases)
    print(f"\nSCORE {passed}/{total} ({passed / total:.0%}) on expected category")
    if failures:
        print("FAILURES")
        print(json.dumps(failures, indent=2, ensure_ascii=False))
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
