import time
from typing import Any

import requests

from api.base_client import is_retryable_transport_error
from common.allure_report import attach_json, record_api_step
from common.response_assertions import assert_response, extract_values


def execute_feed_case(api_calls, env_config: dict[str, Any], case: dict[str, Any], context: dict[str, Any], *, record_report: bool, recorded: dict[str, Any] | None = None):
    max_attempts = case.get("retry", {}).get("max_attempts", 4)
    interval_seconds = case.get("retry", {}).get("interval_seconds", 2)
    attempts = []
    last_response = None
    last_body = None

    for attempt in range(1, max_attempts + 1):
        try:
            response = api_calls.execute(case)
        except requests.RequestException as exc:
            # 读取超时和 SSL EOF 已由公共客户端重试一次，避免叠加重试。
            if is_retryable_transport_error(exc):
                raise
            attempts.append({
                "attempt": attempt,
                "error": f"{type(exc).__name__}: {exc}",
            })
            if attempt < max_attempts:
                time.sleep(interval_seconds)
                continue
            raise

        last_response = response
        last_body = parse_json_response(response)
        attempts.append(build_attempt_summary(attempt, response, last_body))

        if not is_retryable_unauthorized(response, last_body):
            # 在断言前留证，HTTP或业务断言失败也不能丢失真实响应。
            record_final_attempt(case, response, attempts, record_report=record_report)
            body = assert_response(response, case, env_config, context)
            extract_values(response, body, case, context)
            if recorded is not None:
                recorded.update(rendered_case=case, response=response, body=body)
            return body

        if attempt < max_attempts:
            time.sleep(interval_seconds)

    if last_response is not None:
        record_final_attempt(case, last_response, attempts, record_report=record_report)
    raise AssertionError(last_body)


def record_final_attempt(case: dict[str, Any], response, attempts: list[dict[str, Any]], *, record_report: bool) -> None:
    if not record_report:
        return

    record_api_step(case, response)
    if len(attempts) > 1:
        attach_json("重试记录", attempts)


def build_attempt_summary(attempt: int, response, body: dict[str, Any] | None) -> dict[str, Any]:
    summary = {
        "attempt": attempt,
        "status_code": response.status_code,
    }
    if isinstance(body, dict):
        summary.update(
            {
                "code": body.get("code", body.get("error_code")),
                "message": body.get("message"),
            }
        )
    return summary


def is_retryable_unauthorized(response, body: dict[str, Any] | None) -> bool:
    if response.status_code != 401 or not isinstance(body, dict):
        return False
    return body.get("error_code") == 1001 and body.get("message") == "Unauthorized"


def parse_json_response(response) -> dict[str, Any] | None:
    try:
        return response.json()
    except ValueError:
        return None
