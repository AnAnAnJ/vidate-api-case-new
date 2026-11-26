from typing import Any

from common.json_path import get_by_path
from common.template import render_value


def assert_response(response, case: dict[str, Any], env_config: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
    expect = render_value(case.get("expect", {}), context or {})

    assert response.status_code == expect.get("status_code", 200), response.text

    if not expect.get("json_body", True):
        return {}

    body = response.json()

    if "business_code" in expect:
        code = body.get("code", body.get("error_code"))
        assert code == expect["business_code"], body
    elif "business_codes" in expect:
        code = body.get("code", body.get("error_code"))
        assert code in expect["business_codes"], body
    elif "code" in body:
        success_codes = expect.get("success_codes", env_config.get("success_codes", [0, 200]))
        assert body["code"] in success_codes, body

    if "message_contains" in expect:
        assert expect["message_contains"] in body.get("message", ""), body

    for assertion in expect.get("assertions", []):
        assert_json_path(body, assertion)

    return body


def assert_json_path(body: dict[str, Any], assertion: dict[str, Any]) -> None:
    path = assertion["path"]
    operator = assertion.get("operator", "equals")
    actual = get_by_path(body, path)

    if operator == "non_empty":
        assert actual not in (None, "", [], {}), {"path": path, "actual": actual}
        return

    expected = assertion.get("value")
    if operator == "equals":
        assert actual == expected, {"path": path, "actual": actual, "expected": expected}
        return

    if operator == "equals_str":
        assert str(actual) == str(expected), {"path": path, "actual": actual, "expected": expected}
        return

    if operator == "contains_all":
        actual_values = flatten_values(actual)
        missing = [item for item in expected if str(item) not in actual_values]
        assert not missing, {"path": path, "actual": actual, "missing": missing}
        return

    raise AssertionError(f"Unsupported assertion operator: {operator}")


def flatten_values(value: Any) -> set[str]:
    if isinstance(value, dict):
        result: set[str] = set()
        for item in value.values():
            result.update(flatten_values(item))
        return result
    if isinstance(value, list):
        result: set[str] = set()
        for item in value:
            result.update(flatten_values(item))
        return result
    if value is None:
        return set()
    return {str(value)}


def extract_values(response, body: dict[str, Any], case: dict[str, Any], context: dict[str, Any]) -> None:
    for name, paths in case.get("extract", {}).items():
        for path in paths:
            if path.lower().startswith("headers."):
                header_name = path.split(".", 1)[1]
                value = response.headers.get(header_name)
                if value not in (None, ""):
                    context[name] = value
                    break
                continue

            value = get_by_path(body, path)
            if value not in (None, ""):
                context[name] = value
                break
