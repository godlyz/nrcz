from src.utils.json_utils import parse_json


def test_parse_json_with_fence():
    raw = "```json\n{\"a\": 1, \"b\": 2}\n```"
    data = parse_json(raw)
    assert data["a"] == 1
    assert data["b"] == 2


def test_parse_json_plain():
    raw = "{\"ok\": true}"
    data = parse_json(raw)
    assert data["ok"] is True
