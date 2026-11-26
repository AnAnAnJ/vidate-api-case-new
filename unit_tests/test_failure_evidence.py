"""仅使用伪造响应验证失败证据，不请求任何业务环境。"""
import json
from contextlib import nullcontext
from unittest.mock import Mock

import pytest
import requests

from api.base_client import BaseClient
from common import allure_report
from common.feed_retry import execute_feed_case
from tests import test_goods_config as goods


@pytest.fixture
def attachments(monkeypatch):
    """捕获真正的附件内容，检查失败时是否仍包含请求响应。"""
    values = []
    fake = Mock()
    fake.step.side_effect = lambda *_: nullcontext()
    fake.attach.side_effect = lambda body, **kwargs: values.append((kwargs['name'], json.loads(body)))
    monkeypatch.setattr(allure_report, 'allure', fake)
    return values


def response(body, status=200):
    """构造带真实PreparedRequest结构的离线响应。"""
    value = requests.Response()
    value.status_code = status
    value.headers['content-type'] = 'application/json'
    value._content = json.dumps(body).encode()
    value.request = requests.Request('GET', 'https://example.invalid/goods?type=currency').prepare()
    return value


def test_cached_goods_precondition_failure_keeps_original_response(attachments):
    """支付前置失败附本批商品响应，且不重复请求或发送缺少参数的支付。"""
    calls = Mock()
    calls.execute.return_value = response({'code': 1003, 'data': {'data': [
        {'payment': [{'name': 'Apple Pay', 'uuid': 'offline-payment'}]},
    ]}})
    context, state = {}, {}
    goods.test_goods_config(calls, {}, context, state, 'get_currency_goods')
    attachments.clear()
    with pytest.raises(AssertionError, match='payment.uuid'):
        goods.test_goods_config(calls, {}, context, state, 'submit_credit_card')
    assert calls.execute.call_count == 1
    assert any(name == '用例返回结果' and data.get('status_code') == 200 for name, data in attachments)
    assert any(name == '用例请求' and data.get('status') == 'not_sent' for name, data in attachments)


@pytest.mark.parametrize('kind,attempts', [(requests.ReadTimeout, 2), (requests.ConnectionError, 1)])
def test_transport_error_keeps_request_without_faking_response(attachments, kind, attempts):
    """超时与连接失败均保留参数和脱敏请求头，明确没有HTTP响应。"""
    client = BaseClient('https://example.invalid', headers={'Authorization': 'offline-secret'})
    client.session.request = Mock(side_effect=kind('offline transport failure'))
    with pytest.raises(kind):
        client.request('POST', '/pay', params={'type': 'currency'}, json={'amount': 20})
    assert client.session.request.call_count == attempts
    request = next(data for name, data in attachments if name == '用例请求')
    assert request['body'] == {'amount': 20}
    assert request['headers']['Authorization'] == '***'
    assert request['url'].endswith('/pay?type=currency')
    returned = next(data for name, data in attachments if name == '用例返回结果')
    assert returned['status'] == 'no_response' and returned['status_code'] is None


def test_http_failure_in_retry_case_keeps_response_before_assertion(attachments):
    """重试执行器遇到HTTP断言失败时仍附原始错误响应。"""
    calls = Mock()
    calls.execute.return_value = response({'message': 'offline error'}, status=503)
    case = {'id': 'offline', 'request': {'method': 'GET', 'path': '/goods'}, 'expect': {'status_code': 200}}
    with pytest.raises(AssertionError):
        execute_feed_case(calls, {}, case, {}, record_report=True)
    returned = next(data for name, data in attachments if name == '用例返回结果')
    assert returned['status_code'] == 503 and returned['body'] == {'message': 'offline error'}
