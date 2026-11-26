"""离线验证手册用例，不请求业务环境。"""

import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
import requests

from common.auth_session import build_auth_state
from api.base_client import BaseClient
from api.endpoint import Endpoint
from common.config_loader import load_env_config
from common.document_case_loader import load_document_cases
from common.handbook_runner import execute_handbook_case
from tests.test_user_api_handbook import CASES, test_user_api_handbook as run_case

ARCHIVED_CASES = load_document_cases("docs/暂停用例定义.yaml")
ALL_CASES = CASES + ARCHIVED_CASES


def test_catalog_excludes_maintained_routes():
    maintained = {11, 12, 13, 14, 15, 16, 17, 18, 20, 23, 53, 54, 55}
    removed = {1, 4}
    migrated = set(range(27, 34)) | {66}
    assert {int(c["source_id"][4:]) for c in ALL_CASES} == set(range(1, 96)) - maintained - removed - migrated
    assert len({c["id"] for c in ALL_CASES}) == 72
    assert len(CASES) == 43
    assert len(ARCHIVED_CASES) == 29
    retained_passed = {5, 7, 21, 26, 80, 81, 82, 92, 93, 94}
    assert all(case["enabled"] for case in CASES if int(case["source_id"][4:]) in retained_passed)
    assert all(c["blocked_reason"] for c in CASES if not c["enabled"])
    case_map = {c["id"]: c for c in CASES}
    for case in CASES:
        if case["enabled"]:
            assert all(case_map[d]["enabled"] for d in case.get("depends_on", []))


def test_all_ready_cases_share_login_and_isolate_guest():
    env = load_env_config(env_name="test")
    login = build_auth_state(env)["context"]
    login.update(auth_token="global-token", account_uuid="login-user", nickname="AutoUser")
    sent = []
    toggle = False
    matches = {}
    match_counter = 0

    def execute(case):
        nonlocal toggle, match_counter
        req = case["request"]
        assert "${" not in json.dumps(req)
        sent.append(req)
        path = req["path"]
        data = {}
        if path.endswith("/accounts/details") or path.endswith("/auth"):
            data = {"uuid": "login-user", "nickname": login["nickname"]}
        elif path.endswith("/accounts/toggle"):
            toggle = not toggle
            data = {"status": toggle}
        elif path.endswith("/google_translate"):
            data = {"text": "你好"}
        elif path.endswith("/report_tags"):
            data = [{"uuid": "tag"}]
        elif path.endswith("/sms/areas"):
            data = {"default": "US", "areas": [{"area": "1"}]}
        elif path.endswith("/user_history"):
            data = {"list": [{"video_call": {"call_id": "call-a"}}], "remain_call_ids": ["call-b"], "limit": 20}
        elif path.endswith("/batch_video_call"):
            data = [{"video_call": {"call_id": value}} for value in req["json"]["call_ids"]]
        elif path.endswith("/configs/global"):
            data = {"feedback_tags": [{"uuid": "feedback-only-tag"}], "gifts": [{"uuid": "gift", "cost": 1}]}
        elif path.endswith("/accounts/wallet"):
            data = {"balance": 100}
        elif path == "/vidate/v1/video_call/initiate":
            assert req["json"]["uuid"] == env["call_streamer_uuid"]
            data = {"call_id": "current-call"}
        elif path.endswith("/send_gift"):
            assert req["json"] == {"call_id": "current-call", "gift_uuid": "gift"}
        elif path == "/vidate/v1/feedback":
            assert req["json"]["tag_uuids"] == ["feedback-only-tag"]
            assert req["json"]["content"].startswith("自动化测试反馈-")
            assert req["retry_transport"] is False
        elif path.endswith("/feeds/hot"):
            data = {"users": [{"uuid": "guest-target" if "/guest/" in path else "web-target"}]}
        elif path.endswith("/users/details"):
            data = {"uuid": req["params"]["uuid"]}
        elif path.endswith("/match/count"):
            data = {"count": 8 if "/guest/" in path else 5}
        elif path.endswith("/match/initiate"):
            match_counter += 1
            match_id = f"match-{match_counter}"
            matches[match_id] = req["headers"]["Z-Client-Id"]
            data = {"match_uuid": match_id, "streamer_info": {"uuid": "matched-streamer"}}
        elif path.endswith("/initiate_accept") or path.endswith("/initiate_reject"):
            assert matches.pop(req["json"]["match_uuid"]) == req["headers"]["Z-Client-Id"]
        elif path.endswith("/s3_pre_signed_url"):
            assert req["json"]["bytes"] > 0 and req["json"]["width"] > 0
            data = {"file_id": "uploaded-file", "put_url": "https://s3.example.test/upload", "get_url": "https://s3.example.test/file"}
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps({"error_code": 1003, "data": data}).encode()
        return response

    api = SimpleNamespace(execute=execute)
    values = {"env_config": env, "api_calls": api, "api_context": login}
    request = SimpleNamespace(getfixturevalue=values.__getitem__)
    runtime = {"contexts": {}, "states": {}}
    def isolated_account(api, env, auth_state):
        context = auth_state["context"]
        context.update(auth_token=f"isolated-{context['client_uuid']}", account_uuid="isolated-user")
        return context
    put = Mock(status_code=200)
    with patch("common.case_execution.record_api_step"), patch("common.upload_assets.record_api_step"), \
            patch("tests.test_user_api_handbook.ensure_account_ready", side_effect=isolated_account), \
            patch("common.upload_assets.requests.Session") as session:
        session.return_value.__enter__.return_value.put.return_value = put
        for case in CASES:
            if case["enabled"]:
                run_case(case, request, runtime)
    assert not toggle, "开关未恢复"
    assert sum(r["path"] == "/vidate/v1/auth" for r in sent) == 3
    assert runtime["contexts"]["login"]["auth_token"] == "global-token"
    isolated_tokens = {runtime["contexts"][key]["auth_token"] for key in ("login:api_005", "login:api_007")}
    assert len(isolated_tokens) == 2 and "global-token" not in isolated_tokens
    assert runtime["contexts"]["login"]["upload_completed_file_id"] == "uploaded-file"
    uploader = session.return_value.__enter__.return_value
    uploader.put.assert_called_once()
    assert uploader.trust_env is False
    assert uploader.put.call_args.kwargs["headers"] == {"Content-Type": "image/jpeg"}
    assert isinstance(uploader.put.call_args.kwargs["data"], bytes)
    guest_devices = {value["client_uuid"] for key, value in runtime["contexts"].items() if key.startswith("guest")}
    assert len(guest_devices) == 3
    assert runtime["contexts"]["guest"]["client_uuid"] != login["client_uuid"]
    for req in sent:
        if "/guest/" in req["path"]:
            assert "Z-Auth-Token" not in req["headers"]
            assert req["headers"]["Z-Client-Id"] in guest_devices
        elif req["headers"].get("Z-Auth-Token"):
            assert req["headers"]["Z-Auth-Token"] in isolated_tokens | {"global-token"}


def test_missing_variable_fails_before_request():
    api = Mock()
    case = {"id": "example", "request": {"method": "POST", "path": "/example", "json": {"id": "${missing}"}}}
    with pytest.raises(pytest.fail.Exception, match="缺少运行时参数"):
        execute_handbook_case(api, {}, case, {}, {}, {"completed": set(), "failed": {}})
    api.execute.assert_not_called()


def test_new_guest_count_must_be_eight():
    case = next(c for c in CASES if c["id"] == "api_091")
    response = Mock(status_code=200)
    response.json.return_value = {"error_code": 1003, "data": {"count": 5}}
    api = Mock()
    api.execute.return_value = response
    env = load_env_config(env_name="test")
    with patch("common.case_execution.record_api_step"), pytest.raises(AssertionError):
        execute_handbook_case(api, env, case, build_auth_state(env)["context"], {}, {"completed": set(), "failed": {}})


@pytest.mark.parametrize("case_id", ["api_024", "api_068"])
def test_missing_business_data_skips_without_sending_target(case_id):
    case_map = {case["id"]: case for case in ALL_CASES}
    api = Mock()
    response = Mock(status_code=200)
    response.json.return_value = {"error_code": 1003, "data": {"feedback_tags": []}}
    api.execute.return_value = response
    state = {"completed": {"api_067"}, "failed": {},
             "records": {"api_067": {"body": {"data": {"list": [], "remain_call_ids": []}}}}}
    with patch("common.case_execution.record_api_step"), patch("common.handbook_runner.record_not_sent_api_step"):
        with pytest.raises(pytest.skip.Exception):
            execute_handbook_case(api, {}, case_map[case_id], {}, case_map, state)
    assert all(call.args[0]["id"] != case_id for call in api.execute.call_args_list)


@pytest.mark.parametrize("retry,attempts", [(False, 1), (True, 2)])
def test_feedback_can_disable_transport_replay(retry, attempts):
    client = BaseClient("https://example.test")
    with patch.object(client.session, "request", side_effect=requests.exceptions.ReadTimeout("timeout")) as send:
        with patch("api.base_client.record_transport_error"), pytest.raises(requests.exceptions.ReadTimeout):
            Endpoint(client).call({"request": {"method": "POST", "path": "/feedback", "retry_transport": retry}})
    assert send.call_count == attempts


@pytest.mark.parametrize("returned", [["call-b", "call-a"], [], ["other-user-call"]])
def test_batch_history_rejects_wrong_order_missing_or_unrequested_records(returned):
    case_map = {case["id"]: case for case in ALL_CASES}
    context = build_auth_state(load_env_config(env_name="test"))["context"]
    context["auth_token"] = "offline-token"
    response = Mock(status_code=200)
    response.json.return_value = {
        "error_code": 1003,
        "data": [{"video_call": {"call_id": value}} for value in returned],
    }
    state = {"completed": {"api_067"}, "failed": {}, "records": {
        "api_067": {"body": {"data": {
            "list": [{"video_call": {"call_id": "call-a"}}, {"video_call": {"call_id": "call-b"}}],
            "remain_call_ids": [],
        }}},
    }}
    with patch("common.case_execution.record_api_step"), pytest.raises(AssertionError):
        execute_handbook_case(
            Mock(execute=Mock(return_value=response)), {}, case_map["api_068"], context, case_map, state,
        )
