import json
from typing import Any
from urllib.parse import parse_qsl, urlparse

try:
    import allure
except ImportError:  # pragma: no cover
    allure = None


MASKED_HEADERS = {"authorization", "z-auth-token", "x-api-key", "cookie", "set-cookie", "appkey", "checksum"}
IMPORTANT_RESPONSE_HEADERS = {
    "content-type",
    "z-auth-token",
    "p-biz-trace-id",
    "p-biz-error-level",
    "p-biz-error-msg",
    "p-biz-error-msg-detail",
    "access-control-expose-headers",
}
MAX_HEADER_VALUE_LENGTH = 300


def set_case_meta(name: str, feature: str = "API 自动化", story: str | None = None) -> None:
    if allure is None:
        return

    allure.dynamic.title(name)
    allure.dynamic.feature(feature)
    if story:
        allure.dynamic.story(story)


def record_api_step(case: dict[str, Any], response, *, step_name: str | None = None) -> None:
    """在断言前记录真实请求响应，缓存前置可显式标注来源。"""
    if allure is None:
        return

    step_name = step_name or case.get("name") or case.get("id") or case["request"]["path"]
    with allure.step(step_name):
        attach_json("用例接口", build_api_info(case, response))
        attach_json("用例请求", build_request_info(response))
        attach_json("用例返回结果", build_response_info(response))


def record_transport_error(prepared, error: Exception, *, attempt: int) -> None:
    """网络异常仍保留最后一次实际请求；无响应时不伪造HTTP状态或响应体。"""
    if allure is None:
        return
    with allure.step("请求异常"):
        attach_json("用例请求", {
            "method": prepared.method,
            "url": prepared.url,
            "headers": mask_headers(dict(prepared.headers)),
            "body": parse_body(prepared.body),
            "attempt": attempt,
        })
        response = getattr(error, "response", None)
        attach_json("用例返回结果", build_response_info(response) if response is not None else {
            "status": "no_response",
            "status_code": None,
            "body": None,
            "error_type": type(error).__name__,
            "reason": str(error),
        })


def record_not_sent_api_step(case: dict[str, Any], *, status: str, reason: str, dependency: str | None = None) -> None:
    """记录请求前置失败，明确未发送并保留当时可用的参数。"""
    if allure is None:
        return

    request = case.get("request", {})
    attach_json(
        "用例接口",
        {
            "case_id": case.get("id"),
            "case_name": case.get("name"),
            "method": request.get("method"),
            "path": request.get("path"),
            "service": request.get("service"),
            "params": request.get("params"),
        },
    )
    attach_json(
        "用例请求",
        {
            "status": "not_sent",
            "reason": reason,
            "headers": mask_headers(request.get("headers", {})),
            "params": request.get("params"),
            "json": request.get("json"),
        },
    )
    attach_json(
        "用例返回结果",
        {
            "status": status,
            "dependency": dependency,
            "reason": reason,
        },
    )


def attach_json(name: str, data: Any) -> None:
    if allure is None:
        return

    allure.attach(
        json.dumps(data, ensure_ascii=False, indent=2),
        name=name,
        attachment_type=allure.attachment_type.JSON,
    )


def build_api_info(case: dict[str, Any], response) -> dict[str, Any]:
    request = case.get("request", {})
    prepared = response.request
    parsed_url = urlparse(prepared.url)

    return {
        "case_id": case.get("id"),
        "case_name": case.get("name"),
        "method": prepared.method,
        "path": request.get("path") or parsed_url.path,
        "url": f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}",
        "full_url": prepared.url,
        "service": request.get("service"),
        "query": dict(parse_qsl(parsed_url.query, keep_blank_values=True)),
    }


def build_request_info(response) -> dict[str, Any]:
    prepared = response.request
    body = prepared.body

    return {
        "method": prepared.method,
        "url": prepared.url,
        "headers": mask_headers(dict(prepared.headers)),
        "body": parse_body(body),
    }


def build_response_info(response) -> dict[str, Any]:
    return {
        "status_code": response.status_code,
        "elapsed_ms": round(response.elapsed.total_seconds() * 1000, 2),
        "headers": filter_response_headers(dict(response.headers)),
        "body": parse_response_body(response),
    }


def mask_headers(headers: dict[str, Any]) -> dict[str, Any]:
    return {
        key: normalize_header_value(key, value)
        for key, value in headers.items()
    }


def filter_response_headers(headers: dict[str, Any]) -> dict[str, Any]:
    return {
        key: normalize_header_value(key, value)
        for key, value in headers.items()
        if key.lower() in IMPORTANT_RESPONSE_HEADERS
    }


def normalize_header_value(key: str, value: Any) -> Any:
    if key.lower() in MASKED_HEADERS:
        return "***"

    text = str(value)
    if len(text) <= MAX_HEADER_VALUE_LENGTH:
        return value
    return f"{text[:MAX_HEADER_VALUE_LENGTH]}...<truncated {len(text) - MAX_HEADER_VALUE_LENGTH} chars>"


def parse_body(body: Any) -> Any:
    if body in (None, b"", ""):
        return None
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="replace")
    if not isinstance(body, str):
        return body

    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return body


def parse_response_body(response) -> Any:
    content_type = response.headers.get("content-type", "")
    if "json" in content_type.lower():
        try:
            return response.json()
        except ValueError:
            return response.text
    return response.text
