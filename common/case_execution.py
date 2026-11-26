from typing import Any

from common.allure_report import attach_json, record_api_step
from common.feed_retry import execute_feed_case
from common.response_assertions import assert_response, extract_values
from common.template import render_case


def execute_yaml_case(
    api_calls,
    env_config: dict[str, Any],
    case: dict[str, Any],
    context: dict[str, Any],
    *,
    record_report: bool,
    record_meta: bool = False,
    set_meta=None,
    recorded: dict[str, Any] | None = None,
):
    rendered_case = render_case(case, context)
    if record_meta and set_meta:
        set_meta(rendered_case)

    if rendered_case.get("candidates"):
        return execute_candidate_case(
            api_calls,
            env_config,
            case,
            context,
            record_report=record_report,
            recorded=recorded,
        )

    if rendered_case.get("retry"):
        return execute_feed_case(
            api_calls,
            env_config,
            rendered_case,
            context,
            record_report=record_report,
            recorded=recorded,
        )

    response = api_calls.execute(rendered_case)
    if record_report:
        record_api_step(rendered_case, response)

    if recorded is not None:
        recorded.update(rendered_case=rendered_case, response=response)

    body = assert_response(response, rendered_case, env_config, context)
    extract_values(response, body, rendered_case, context)
    if recorded is not None:
        recorded.update(rendered_case=rendered_case, response=response, body=body)
    return body


def execute_candidate_case(
    api_calls,
    env_config: dict[str, Any],
    case: dict[str, Any],
    context: dict[str, Any],
    *,
    record_report: bool,
    recorded: dict[str, Any] | None = None,
):
    spec = case["candidates"]
    bind_name = spec["bind"]
    candidate_values = list(context.get(spec["source"]) or [])
    current_value = context.get(bind_name)
    if current_value and current_value not in candidate_values:
        candidate_values.insert(0, current_value)

    assert candidate_values, spec.get("empty_message") or f"没有可用于 {bind_name} 的候选数据"

    skipped = []
    skip_when = spec.get("skip_when") or {}
    for candidate in candidate_values:
        context[bind_name] = candidate
        rendered_case = render_case(case, context)
        response = api_calls.execute(rendered_case)
        if record_report:
            record_api_step(rendered_case, response)

        body = parse_json_body(response)
        if matches_skip_when(response, body, skip_when):
            skipped.append({"value": candidate, "response": body})
            continue

        body = assert_response(response, rendered_case, env_config, context)
        extract_values(response, body, rendered_case, context)
        if recorded is not None:
            recorded.update(rendered_case=rendered_case, response=response, body=body)
        return body

    if record_report and skipped:
        attach_json("候选重试记录", skipped)
    raise AssertionError({"message": spec.get("exhausted_message", "所有候选都不可用"), "attempts": skipped})


def matches_skip_when(response, body: dict[str, Any] | None, skip_when: dict[str, Any]) -> bool:
    if not skip_when or not isinstance(body, dict):
        return False
    if "status_code" in skip_when and response.status_code != skip_when["status_code"]:
        return False
    if "error_code" in skip_when and body.get("error_code") != skip_when["error_code"]:
        return False
    return bool(skip_when)


def parse_json_body(response) -> dict[str, Any] | None:
    try:
        return response.json()
    except ValueError:
        return None
