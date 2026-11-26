import pytest

from common.allure_report import set_case_meta
from common.auth_session import build_auth_state
from common.account_ready import ensure_account_ready
from common.case_execution import execute_yaml_case
from common.dependent_case_runner import get_run_state, run_dependent_case
from common.document_case_loader import load_document_cases
from common.handbook_runner import execute_handbook_case


CASES = load_document_cases("testcases/handbook/user_api.yaml")
CASE_MAP = {case["id"]: case for case in CASES}


@pytest.fixture(scope="module")
def handbook_runtime():
    return {"contexts": {}, "states": {}}


@pytest.mark.parametrize(
    "case", [
        pytest.param(
            case, id=f"{case['id']}-{case['name']}",
            marks=[] if case["enabled"] else pytest.mark.skip(reason=case["blocked_reason"]),
        )
        for case in CASES
    ],
)
def test_user_api_handbook(case, request, handbook_runtime):
    set_case_meta(case["name"], feature="用户端接口手册补充", story=case["source_id"])
    env = request.getfixturevalue("env_config")
    if env["name"] == "prod" and case["id"] == "api_005":
        pytest.skip("prod 跳过注销账号，保护固定测试账号")

    api = request.getfixturevalue("api_calls")
    identity = case["identity"]
    isolated = case["id"] in {"api_005", "api_007"}
    separate_guest = case["id"] in {"api_093", "api_094"}
    context_key = f"{identity}:{case['id']}" if isolated or separate_guest else identity
    contexts = handbook_runtime["contexts"]
    state = get_run_state(handbook_runtime["states"], context_key)
    if context_key not in contexts:
        if identity == "login":
            context = (
                ensure_account_ready(api, env, build_auth_state(env))
                if isolated else dict(request.getfixturevalue("api_context"))
            )
            # UUID 来自同一次登录身份的真实账户详情，不把 token 当用户 UUID。
            details = next(c for c in load_document_cases("testcases/docs/user_info.yaml")
                           if c["id"] == "get_account_details")
            execute_yaml_case(api, env, details, context, record_report=True)
            assert context.get("account_uuid"), "账户详情未返回当前登录用户 UUID"
        else:
            # 游客和无鉴权接口使用独立随机设备，ios_login 不含 Z-Auth-Token。
            context = build_auth_state(env)["context"]
        contexts[context_key] = context
    context = contexts[context_key]
    if identity == "login":
        run_dependent_case(
            api, env, CASE_MAP["api_057"], context, case_map=CASE_MAP, state=state,
        )
    if case["id"] == "api_002":
        context = {**context, "nickname": "".join(context["nickname"].split())}
    execute_handbook_case(api, env, case, context, CASE_MAP, state)
    if case["id"] == "api_002":
        # 通过回读验证实际写入，而不只检查成功业务码。
        body = execute_yaml_case(api, env, CASE_MAP["api_003"], context, record_report=True)
        assert body["data"]["nickname"] == context["nickname"], body
