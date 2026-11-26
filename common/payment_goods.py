"""从商品配置中按支付类型选取对应的支付 UUID。"""


def payment_name_matches(actual, expected):
    if not isinstance(actual, str) or not isinstance(expected, str):
        return False
    actual = " ".join(actual.split()).casefold()
    expected = " ".join(expected.split()).casefold()
    card_names = {"credit card", "credit / debit card"}
    return actual == expected or actual in card_names and expected in card_names


def find_payment_uuid(goods, payment_name):
    if isinstance(goods, list):
        for item in goods:
            value = find_payment_uuid(item, payment_name)
            if value:
                return value
    elif isinstance(goods, dict):
        for payment in goods.get("payment", []):
            if payment_name_matches(payment.get("name"), payment_name) and payment.get("uuid"):
                return payment["uuid"]
        for key, item in goods.items():
            if key != "payment" and isinstance(item, (list, dict)):
                value = find_payment_uuid(item, payment_name)
                if value:
                    return value
    return None
