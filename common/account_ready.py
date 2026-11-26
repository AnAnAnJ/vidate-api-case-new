from typing import Any

from common.auth_session import ensure_onboarded
from common.case_execution import execute_yaml_case
from common.document_case_loader import load_document_cases
from common.document_case_runner import build_case_context


ACCOUNT_READY_CASE_IDS = ("update_nickname", "update_intro", "update_hobby_tag")


def ensure_account_ready(api_calls, env_config: dict[str, Any], auth_state: dict[str, Any]) -> dict[str, Any]:
    if auth_state.get("account_ready"):
        return auth_state["account_ready_context"]

    auth_context = ensure_onboarded(api_calls, env_config, auth_state, record_report=False)
    context = build_case_context(auth_context)
    case_map = {
        case["id"]: case
        for case in load_document_cases("testcases/docs/user_info.yaml")
        if case.get("enabled", True)
    }
    results = {}

    for case_id in ACCOUNT_READY_CASE_IDS:
        case = case_map[case_id]
        recorded = {}
        body = execute_yaml_case(api_calls, env_config, case, context, record_report=False, recorded=recorded)
        results[case_id] = recorded
        results[case_id]["body"] = body

    auth_state["account_ready"] = True
    auth_state["account_ready_context"] = context
    auth_state["account_ready_results"] = results
    return context
