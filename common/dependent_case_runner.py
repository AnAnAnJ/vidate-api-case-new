import pytest

from common.allure_report import record_not_sent_api_step, set_case_meta
from common.case_execution import execute_yaml_case
from common.dependency_context import has_dependency_data
from common.template import render_case


def get_run_state(case_run_state: dict, name: str) -> dict:
    return case_run_state.setdefault(name, {"completed": set(), "failed": {}})


def set_document_case_meta(case):
    set_case_meta(
        case.get("name", case["id"]),
        feature=case.get("document", "API 自动化"),
        story=case.get("name"),
    )


def run_dependent_case(api_calls, env_config, case, context, *, case_map, state, record_report=True, record_meta=False):
    ensure_dependencies(api_calls, env_config, case, context, case_map=case_map, state=state)
    return execute_and_cache(
        api_calls,
        env_config,
        case,
        context,
        state=state,
        record_report=record_report,
        record_meta=record_meta,
    )


def ensure_dependencies(api_calls, env_config, case, context, *, case_map, state):
    for dependency_id in case.get("depends_on", []):
        dependency_case = case_map[dependency_id]
        if has_dependency_data(dependency_case, context):
            state["completed"].add(dependency_id)
            continue
        if dependency_id in state["completed"]:
            continue
        if dependency_id in state["failed"]:
            fail_for_dependency(case, dependency_id, context, case_map=case_map, state=state)

        try:
            execute_and_cache(
                api_calls,
                env_config,
                dependency_case,
                context,
                state=state,
                record_report=True,
                record_meta=False,
            )
        except AssertionError:
            fail_for_dependency(case, dependency_id, context, case_map=case_map, state=state)


def execute_and_cache(api_calls, env_config, case, context, *, state, record_report, record_meta):
    """缓存本批实际响应，后续前置失败可复用证据而不重复请求。"""
    case_id = case["id"]
    if case_id in state["completed"]:
        return
    if case_id in state["failed"]:
        pytest.fail(state["failed"][case_id], pytrace=False)

    recorded = state.setdefault("records", {}).setdefault(case_id, {})
    try:
        body = execute_yaml_case(
            api_calls,
            env_config,
            case,
            context,
            record_report=record_report,
            record_meta=record_meta,
            set_meta=set_document_case_meta,
            recorded=recorded,
        )
    except AssertionError as error:
        state["failed"][case_id] = format_case_failure(case, error)
        raise

    state["completed"].add(case_id)
    return body


def fail_for_dependency(case, dependency_id, context, *, case_map, state):
    dependency_case = case_map[dependency_id]
    dependency_name = dependency_case.get("name", dependency_id)
    case_name = case.get("name", case["id"])
    reason = state["failed"].get(dependency_id, "依赖用例未成功，无法获取关联数据")
    record_not_sent_api_step(
        render_case(case, context),
        status="dependency_failed",
        reason=f"依赖 {dependency_name} 失败，未发送当前接口。失败原因：{reason}",
        dependency=dependency_name,
    )
    pytest.fail(f"{case_name} 依赖 {dependency_name} 失败，未重复请求前置接口。失败原因：{reason}", pytrace=False)


def format_case_failure(case, error):
    case_name = case.get("name", case["id"])
    return f"{case_name} 执行失败：{error}"
