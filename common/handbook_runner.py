"""执行手册补充用例，隔离身份并检查运行时参数。"""

import json
import re
from uuid import uuid4

import pytest

from common.allure_report import record_not_sent_api_step
from common.case_execution import execute_yaml_case
from common.dependent_case_runner import run_dependent_case
from common.handbook_data import MissingBusinessData, prepare_gift, prepare_goods, read_global_config
from common.template import render_case
from common.upload_assets import execute_upload_case


def execute_handbook_case(api_calls, env_config, case, context, case_map, state):
    if case["id"] in state["completed"]:
        return None
    if case["id"] == "api_058":
        context["call_streamer_uuid"] = env_config["call_streamer_uuid"]
    for dependency_id in case.get("depends_on", []):
        execute_handbook_case(
            api_calls, env_config, case_map[dependency_id], context, case_map, state,
        )
    if case["id"] == "api_026":
        body = execute_upload_case(api_calls, env_config, case, context)
        state["completed"].add(case["id"])
        return body
    if case["id"] in {"api_081", "api_082", "api_093", "api_094"}:
        guest = case["id"] in {"api_093", "api_094"}
        source = case_map["api_092" if guest else "api_080"]
        match_key = "guest_match_uuid" if guest else "login_match_uuid"
        context.pop(match_key, None)
        context.pop("match_uuid", None)
        # 每个接受/拒绝分支都真实发起一条新匹配，不使用依赖缓存复用相斥记录。
        execute_yaml_case(api_calls, env_config, source, context, record_report=True)
        context["match_uuid"] = context.get(match_key)
        assert isinstance(context["match_uuid"], str) and context["match_uuid"], "匹配未返回 UUID"
    if case["id"] == "api_024":
        # 反馈标签属于全局配置，不复用举报标签；每次反馈保留唯一关联标记。
        config = read_global_config(api_calls, env_config, case, context)
        tags = config.get("feedback_tags")
        assert isinstance(tags, list), "全局配置 feedback_tags 应为列表"
        if not tags:
            skip_unavailable(case, context, "全局配置 feedback_tags 为空，缺少反馈标签")
        tag = tags[0]
        assert isinstance(tag, dict) and isinstance(tag.get("uuid"), str) and tag["uuid"], tags
        context.update(feedback_tag_uuid=tag["uuid"], feedback_content=f"自动化测试反馈-{uuid4().hex}")
    if case["id"] in {"api_069", "api_084"}:
        try:
            prepare_gift(api_calls, env_config, case, context)
        except MissingBusinessData as error:
            skip_unavailable(case, context, str(error))
    if case["id"] in {"api_043", "api_044"}:
        try:
            prepare_goods(case, context)
        except MissingBusinessData as error:
            skip_unavailable(case, context, str(error))
    if case["id"] == "api_068":
        history = state["records"]["api_067"]["body"]["data"]
        assert isinstance(history.get("list"), list), history
        assert isinstance(history.get("remain_call_ids"), list), history
        # 优先使用首屏已有详情的记录，可回读核对；不足时才取后续页 ID。
        first_ids = [item["video_call"]["call_id"] for item in history["list"]]
        ids = list(dict.fromkeys(first_ids + history["remain_call_ids"]))[:20]
        assert all(isinstance(value, str) and value for value in ids), ids
        if not ids:
            skip_unavailable(case, context, "当前用户没有非 match 通话历史，无法批量查询")
        context["history_call_ids"] = ids
    rendered = render_case(case, context)
    missing = sorted(set(re.findall(r"\$\{([^}]+)\}", json.dumps(rendered["request"]))))
    if missing:
        reason = f"缺少运行时参数: {', '.join(missing)}"
        record_not_sent_api_step(rendered, status="missing_context", reason=reason)
        pytest.fail(reason, pytrace=False)
    if case["id"] == "api_006":
        # 翻转接口以第二次调用恢复原状态，不能按设置指定值处理。
        first = execute_yaml_case(api_calls, env_config, case, context, record_report=True)
        try:
            assert isinstance(first.get("data", {}).get("status"), bool), first
        finally:
            restored = execute_yaml_case(api_calls, env_config, case, context, record_report=True)
        assert isinstance(restored.get("data", {}).get("status"), bool), restored
        assert restored.get("data", {}).get("status") is not first["data"]["status"], restored
        return first
    body = run_dependent_case(
        api_calls, env_config, case, context,
        case_map=case_map, state=state, record_meta=True,
    )
    if body is None:
        return None
    if case["id"] == "api_067":
        assert isinstance(body["data"].get("list"), list), body
        assert isinstance(body["data"].get("remain_call_ids"), list), body
    if case["id"] == "api_068":
        assert isinstance(body["data"], list), body
        returned = [item["video_call"]["call_id"] for item in body["data"]]
        requested = context["history_call_ids"]
        assert returned == [value for value in requested if value in returned], body
        assert all(value in returned for value in first_ids[:20]), body
    if case["id"] in {"api_079", "api_091"}:
        count = body["data"].get("count")
        assert type(count) is int and count >= 0, body
    return body


def skip_unavailable(case, context, reason):
    record_not_sent_api_step(render_case(case, context), status="missing_test_data", reason=reason)
    pytest.skip(reason)
