import pytest

from common.document_case_runner import document_case_id, load_enabled_document_cases
from common.dependent_case_runner import get_run_state, run_dependent_case, set_document_case_meta
from common.payment_goods import find_payment_uuid
from common.allure_report import record_api_step, record_not_sent_api_step
from common.template import render_case


CASES = load_enabled_document_cases("testcases/docs/goods_config.yaml")
CASE_MAP = {case["id"]: case for case in CASES}


@pytest.mark.smoke
@pytest.mark.parametrize("case_id", [document_case_id(case) for case in CASES])
def test_goods_config(api_calls, env_config, api_context, case_run_state, case_id):
    """缺少支付配置时附上真实商品响应及未发送的支付参数。"""
    case = CASE_MAP[case_id]
    set_document_case_meta(case)
    state = get_run_state(case_run_state, "goods_config")
    if case.get("payment_name"):
        run_dependent_case(
            api_calls, env_config, CASE_MAP["get_currency_goods"], api_context,
            case_map=CASE_MAP, state=state,
        )
        payment_uuid = find_payment_uuid(api_context.get("currency_goods"), case["payment_name"])
        if not payment_uuid:
            reason = f"商品配置中未找到 {case['payment_name']} 的 payment.uuid"
            previous = state.get("records", {}).get("get_currency_goods", {})
            if previous.get("response") is not None:
                record_api_step(previous["rendered_case"], previous["response"],
                                step_name="前置接口：获取商品配置（本批缓存，未重复请求）")
            record_not_sent_api_step(render_case(case, api_context), status="precondition_failed",
                                     reason=reason, dependency="get_currency_goods")
        assert payment_uuid, f"商品配置中未找到 {case['payment_name']} 的 payment.uuid"
        api_context["payment_uuid"] = payment_uuid
    run_dependent_case(
        api_calls, env_config, case, api_context,
        case_map=CASE_MAP, state=state, record_meta=True,
    )
