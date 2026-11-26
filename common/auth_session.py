import json
import os
from pathlib import Path
from typing import Any

from common.allure_report import record_api_step
from common.flow_loader import load_flows
from common.random_data import client_uuid, nickname, web_client_uuid
from common.response_assertions import assert_response, extract_values
from common.template import render_case


AUTH_FLOW_ID = "auth_register_login_positive"
LOGIN_STEP_ID = "login_device_quick"


def build_auth_state(env_config: dict[str, Any]) -> dict[str, Any]:
    persisted = load_persisted_auth_state(env_config)
    context = {
        "client_uuid": persisted.get("client_uuid") or client_uuid(),
        "web_client_uuid": persisted.get("web_client_uuid") or web_client_uuid(),
        "nickname": nickname(),
        "z_user_agent": env_config["z_user_agent"],
        "z_app_info": env_config["z_app_info"],
        "z_web_frame_ver": env_config["z_web_frame_ver"],
        "z_service_name": env_config["z_service_name"],
        "auth_token": persisted.get("auth_token"),
        "account_uuid": persisted.get("account_uuid"),
    }
    return {
        "context": context,
        "completed_step_index": -1,
        "login_report_recorded": False,
    }


def auth_state_path(env_config: dict[str, Any]) -> Path | None:
    if env_config.get("name") != "prod":
        return None
    configured = os.getenv("API_FIXED_AUTH_STATE_FILE")
    return Path(configured) if configured else Path("work/prod-auth-state.json")


def load_persisted_auth_state(env_config: dict[str, Any]) -> dict[str, Any]:
    path = auth_state_path(env_config)
    if path is None or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def persist_auth_state(env_config: dict[str, Any], context: dict[str, Any]) -> None:
    path = auth_state_path(env_config)
    if path is None or not context.get("auth_token"):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps({
        "client_uuid": context.get("client_uuid"),
        "web_client_uuid": context.get("web_client_uuid"),
        "auth_token": context["auth_token"],
        "account_uuid": context.get("account_uuid"),
    }, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def load_auth_flow() -> dict[str, Any]:
    return next(flow for flow in load_flows() if flow["id"] == AUTH_FLOW_ID)


def load_login_step() -> dict[str, Any]:
    return next(step for step in load_auth_flow()["steps"] if step["id"] == LOGIN_STEP_ID)


def ensure_login(api_calls, env_config: dict[str, Any], auth_state: dict[str, Any], *, record_report: bool) -> dict[str, Any]:
    context = auth_state["context"]

    if context.get("auth_token"):
        if record_report and not auth_state.get("login_report_recorded") and auth_state.get("login_case"):
            record_api_step(auth_state["login_case"], auth_state["login_response"])
            auth_state["login_report_recorded"] = True
        return context

    step = render_case(load_login_step(), context)
    response = api_calls.execute(step)
    if record_report:
        record_api_step(step, response)
        auth_state["login_report_recorded"] = True

    body = assert_response(response, step, env_config, context)
    extract_values(response, body, step, context)

    assert context.get("auth_token"), "登录成功但没有提取到 Z-Auth-Token"
    persist_auth_state(env_config, context)
    auth_state["login_case"] = step
    auth_state["login_response"] = response
    auth_state["completed_step_index"] = max(auth_state["completed_step_index"], login_step_index())
    return context


def login_step_index() -> int:
    return next(index for index, step in enumerate(load_auth_flow()["steps"]) if step["id"] == LOGIN_STEP_ID)


def execute_auth_step(api_calls, env_config: dict[str, Any], raw_step: dict[str, Any], auth_state: dict[str, Any], *, record_report: bool) -> dict[str, Any]:
    context = auth_state["context"]
    step = render_case(raw_step, context)
    response = api_calls.execute(step)
    if record_report:
        record_api_step(step, response)

    body = assert_response(response, step, env_config, context)
    extract_values(response, body, step, context)
    return body


def ensure_onboarded(api_calls, env_config: dict[str, Any], auth_state: dict[str, Any], *, record_report: bool) -> dict[str, Any]:
    """Login and finish registration so APIs that reject incomplete accounts can run in any test order."""
    ensure_login(api_calls, env_config, auth_state, record_report=record_report)

    for index, step in enumerate(load_auth_flow()["steps"]):
        if step["id"] == LOGIN_STEP_ID or auth_state["completed_step_index"] >= index:
            continue
        execute_auth_step(api_calls, env_config, step, auth_state, record_report=record_report)
        auth_state["completed_step_index"] = index

    return auth_state["context"]
