"""前置接口数据关联的离线验证，不调用业务服务。"""

import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
import requests

from common.auth_session import build_auth_state
from common.config_loader import load_env_config
from common.document_case_loader import load_document_cases
from common.handbook_data import MissingBusinessData, prepare_gift, prepare_goods
from common.handbook_runner import execute_handbook_case
from tests.test_user_api_handbook import CASE_MAP as ACTIVE_CASE_MAP

CASE_MAP = {
    **{case["id"]: case for case in load_document_cases("docs/暂停用例定义.yaml")},
    **ACTIVE_CASE_MAP,
}


def response(data):
    result = requests.Response()
    result.status_code = 200
    result._content = json.dumps({"error_code": 1003, "data": data}).encode()
    return result


def test_gift_uses_config_uuid_and_live_balance_without_sending_gift():
    api = Mock()
    api.execute.side_effect = [
        response({"gifts": [
            {"uuid": "expensive", "cost": "50"},
            {"uuid": "affordable", "cost": "2.50"},
            {"uuid": "medium", "cost": 10},
        ]}),
        response({"balance": "3.00"}),
    ]
    context = {"gift_uuid": "stale-gift", "gift_balance_before": "999"}
    with patch("common.case_execution.record_api_step"):
        prepare_gift(api, {}, CASE_MAP["api_069"], context)
    assert context["gift_uuid"] == "affordable"
    assert context["gift_cost"] == "2.50"
    assert context["gift_balance_before"] == "3.00"
    assert [call.args[0]["request"]["path"] for call in api.execute.call_args_list] == [
        "/vidate/v1/configs/global", "/vidate/v1/accounts/wallet",
    ]


@pytest.mark.parametrize("cost", ["invalid", "NaN", "Infinity", "-1", None, True])
def test_gift_invalid_cost_fails_instead_of_becoming_free(cost):
    api = Mock()
    api.execute.side_effect = [
        response({"gifts": [{"uuid": "gift", "cost": cost}]}),
        response({"balance": 100}),
    ]
    with patch("common.case_execution.record_api_step"), pytest.raises(AssertionError):
        prepare_gift(api, {}, CASE_MAP["api_084"], {})


def test_unaffordable_gift_reports_missing_business_data():
    api = Mock()
    api.execute.side_effect = [
        response({"gifts": [{"uuid": "gift", "cost": "5"}]}),
        response({"balance": "4.99"}),
    ]
    with patch("common.case_execution.record_api_step"), pytest.raises(MissingBusinessData, match="余额不足"):
        prepare_gift(api, {}, CASE_MAP["api_084"], {})


def test_order_dependency_uses_vidate_payment_and_never_common_order():
    env = load_env_config(env_name="test")
    context = build_auth_state(env)["context"]
    context.update(auth_token="offline-token", payment_uuid="common-payment", order_no="common-order")
    sent = []

    def execute(case):
        sent.append(case["request"])
        if case["id"] == "api_041":
            return response([{"product_id": "coin", "payment": [{"uuid": "vidate-payment"}]}])
        if case["id"] == "api_044":
            assert case["request"]["json"]["payment_uuid"] == "vidate-payment"
            assert case["request"]["retry_transport"] is False
            return response({"platform": "sandbox", "pay_args": {"order_no": "vidate-order"}})
        assert case["request"]["params"]["order_no"] == "vidate-order"
        return response({"status": "pending"})

    # 单独执行下游用例时也应递归准备商品和同一服务订单，不能依赖用例收集顺序。
    api = SimpleNamespace(execute=execute)
    state = {"completed": set(), "failed": {}}
    with patch("common.case_execution.record_api_step"):
        execute_handbook_case(api, env, CASE_MAP["api_045"], context, CASE_MAP, state)
        execute_handbook_case(api, env, CASE_MAP["api_045"], context, CASE_MAP, state)
    assert len(sent) == 3


def test_empty_goods_does_not_fall_back_to_common_payment():
    context = {"vidate_goods": [], "payment_uuid": "common-payment"}
    with pytest.raises(MissingBusinessData):
        prepare_goods(CASE_MAP["api_044"], context)
    assert "vidate_payment_uuid" not in context


@pytest.mark.parametrize("case_id,key", [("api_081", "login_match_uuid"), ("api_093", "guest_match_uuid")])
def test_branch_cannot_reuse_stale_match_when_new_match_has_no_uuid(case_id, key):
    env = load_env_config(env_name="test")
    context = build_auth_state(env)["context"]
    context.update(auth_token="offline-token", match_uuid="stale-match")
    context[key] = "stale-match"
    api = Mock()
    api.execute.return_value = response({})
    with patch("common.case_execution.record_api_step"), pytest.raises(AssertionError, match="匹配未返回 UUID"):
        execute_handbook_case(api, env, CASE_MAP[case_id], context, CASE_MAP, {"completed": set(), "failed": {}})
    assert api.execute.call_count == 1
    assert api.execute.call_args.args[0]["id"] in {"api_080", "api_092"}
