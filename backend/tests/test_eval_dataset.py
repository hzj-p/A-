import json
from pathlib import Path

from app.services.nl_query import ALLOWED_FIELDS, ALLOWED_INTENTS, ALLOWED_METRICS


def test_eval_questions_are_valid():
    path = Path(__file__).resolve().parents[1] / "eval" / "questions.json"
    cases = json.loads(path.read_text(encoding="utf-8"))
    assert len(cases) >= 15
    for case in cases:
        assert case["message"]
        intents = set(case.get("intents") or [case["intent"]])
        assert intents <= ALLOWED_INTENTS
        if "metric" in case:
            assert case["metric"] in ALLOWED_METRICS
        assert set(case.get("fields") or []) <= ALLOWED_FIELDS
