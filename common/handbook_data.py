"""手册用例的真实前置数据准备，不创建订单、通话或匹配记录。"""

from decimal import Decimal, InvalidOperation

from common.case_execution import execute_yaml_case


class MissingBusinessData(Exception):
    """配置正确但没有满足条件的业务数据。"""


def read_global_config(api_calls, env_config, case, context):
    return read_data(
        api_calls, env_config, case, context,
        "handbook_global_config", "/vidate/v1/configs/global",
    )


def read_data(api_calls, env_config, case, context, case_id, path):
    query = {
        "id": case_id,
        "name": case_id,
        "request": {
            **case["request"], "method": "GET", "path": path,
            "params": {}, "json": None,
        },
        "expect": {"status_code": 200, "business_code": 1003},
    }
    return execute_yaml_case(
        api_calls, env_config, query, context, record_report=True,
    )["data"]


def parse_amount(value):
    assert not isinstance(value, bool), "金额不能为布尔值"
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise AssertionError(f"金额无法解析: {value!r}") from None
    assert amount.is_finite() and amount >= 0, f"金额无效: {value!r}"
    return amount


def prepare_gift(api_calls, env_config, case, context):
    # 钱包需即时回读，不能复用可能已被其它计费用例消耗的余额。
    config = read_global_config(api_calls, env_config, case, context)
    gifts = config.get("gifts")
    assert isinstance(gifts, list), "全局配置 gifts 应为列表"
    if not gifts:
        raise MissingBusinessData("全局配置 gifts 为空，缺少有效礼物")
    wallet = read_data(
        api_calls, env_config, case, context,
        "gift_wallet_baseline", "/vidate/v1/accounts/wallet",
    )
    balance = parse_amount(wallet["balance"])
    candidates = []
    for gift in gifts:
        assert isinstance(gift, dict) and isinstance(gift.get("uuid"), str) and gift["uuid"], gift
        cost = parse_amount(gift.get("cost"))
        if cost <= balance:
            candidates.append((cost, gift["uuid"]))
    if not candidates:
        raise MissingBusinessData("当前钱包余额不足以支付配置中的任何礼物")
    cost, gift_uuid = min(candidates)
    # 金额仅用于本地比较/断言，不向请求 JSON 注入 Decimal。
    context.update(gift_uuid=gift_uuid, gift_cost=str(cost), gift_balance_before=str(balance))


def prepare_goods(case, context):
    goods = context["vidate_goods"]
    assert isinstance(goods, list), "本服务商品 data 应为列表"
    for good in goods:
        assert isinstance(good, dict), good
        if case["id"] == "api_043":
            product_id = good.get("product_id")
            if isinstance(product_id, str) and product_id:
                context["vidate_product_id"] = product_id
                return
        else:
            payments = good.get("payment", [])
            assert isinstance(payments, list), good
            for payment in payments:
                assert isinstance(payment, dict), payment
                if isinstance(payment.get("uuid"), str) and payment["uuid"]:
                    context["vidate_payment_uuid"] = payment["uuid"]
                    return
    raise MissingBusinessData("本服务商品列表缺少可用 product_id 或 payment.uuid")
