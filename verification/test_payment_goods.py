"""不同环境卡支付名称兼容，必须返回支付方式 UUID。"""

import pytest

from common.payment_goods import find_payment_uuid


@pytest.mark.parametrize("actual", ["Credit Card", "Credit / Debit Card", "  credit card  "])
@pytest.mark.parametrize("expected", ["Credit Card", "Credit / Debit Card"])
def test_card_names_select_payment_uuid_in_nested_goods(actual, expected):
    goods = [{"uuid": "goods-uuid", "payment": [
        {"name": "Apple Pay", "uuid": "apple-payment"},
        {"name": actual, "uuid": "card-payment"},
    ]}]
    assert find_payment_uuid(goods, expected) == "card-payment"


def test_card_alias_does_not_select_other_payment_types():
    goods = {"data": [{"payment": [
        {"name": "Apple Pay", "uuid": "apple-payment"},
        {"name": "Gift Card", "uuid": "gift-payment"},
    ]}]}
    assert find_payment_uuid(goods, "Credit Card") is None
    assert find_payment_uuid(goods, "Apple Pay") == "apple-payment"
