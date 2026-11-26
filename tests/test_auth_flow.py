from pathlib import Path

import pytest

from common.allure_report import record_api_step, set_case_meta
from common.auth_session import AUTH_FLOW_ID, LOGIN_STEP_ID, ensure_login
from common.flow_loader import load_flows
from common.random_data import client_uuid
from common.response_assertions import assert_response, extract_values
from common.template import render_case, render_value


FLOWS = [flow for flow in load_flows() if flow.get("enabled", True)]
STEP_CASES = [
    {
        "flow": flow,
        "step_index": index,
        "raw_step": step,
    }
    for flow in FLOWS
    for index, step in enumerate(flow["steps"])
]


def step_case_id(case):
    flow_name = Path(case["flow"]["source_file"]).stem
    step = case["raw_step"]
    return f"{flow_name}__{step['id']}"


STEP_CASE_MAP = {step_case_id(case): case for case in STEP_CASES}


def get_flow_state(flow, env_config, auth_state, flow_states):
    flow_id = flow["id"]
    if flow_id == AUTH_FLOW_ID:
        return auth_state

    if flow_id not in flow_states:
        context = render_value(dict(flow.get("variables", {})), {})
        context.update(
            {
                "client_uuid": client_uuid(),
                "z_user_agent": env_config["z_user_agent"],
                "z_app_info": env_config["z_app_info"],
                "z_web_frame_ver": env_config["z_web_frame_ver"],
                "z_service_name": env_config["z_service_name"],
            }
        )
        flow_states[flow_id] = {
            "context": context,
            "completed_step_index": -1,
        }
    return flow_states[flow_id]


def execute_flow_step(api_calls, env_config, raw_step, state, *, record_report):
    if raw_step["id"] == LOGIN_STEP_ID:
        ensure_login(api_calls, env_config, state, record_report=record_report)
        return

    execute_step(api_calls, env_config, raw_step, state["context"], record_report=record_report)


def execute_step(api_calls, env_config, raw_step, context, *, record_report):
    step = render_case(raw_step, context)
    response = api_calls.execute(step)
    if record_report:
        record_api_step(step, response)

    body = assert_response(response, step, env_config, context)
    extract_values(response, body, step, context)


def ensure_previous_steps(api_calls, env_config, flow, state, target_index):
    while state["completed_step_index"] < target_index - 1:
        next_index = state["completed_step_index"] + 1
        execute_flow_step(
            api_calls,
            env_config,
            flow["steps"][next_index],
            state,
            record_report=False,
        )
        state["completed_step_index"] = next_index


@pytest.mark.smoke
@pytest.mark.parametrize("case_id", list(STEP_CASE_MAP))
def test_auth_positive_step(api_calls, env_config, auth_state, flow_states, case_id):
    case = STEP_CASE_MAP[case_id]
    flow = case["flow"]
    raw_step = case["raw_step"]
    step_index = case["step_index"]
    flow_name = Path(flow["source_file"]).stem

    set_case_meta(raw_step.get("name", raw_step["id"]), feature=flow_name, story=raw_step.get("name"))

    state = get_flow_state(flow, env_config, auth_state, flow_states)
    ensure_previous_steps(api_calls, env_config, flow, state, step_index)
    execute_flow_step(api_calls, env_config, raw_step, state, record_report=True)
    state["completed_step_index"] = max(state["completed_step_index"], step_index)
