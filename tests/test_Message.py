import pytest

from common.allure_report import attach_json, record_api_step, record_not_sent_api_step, set_case_meta
from common.document_case_runner import load_enabled_document_cases
from common.netease_message import assert_netease_response, send_text_message
from common.random_data import message_text
from common.response_assertions import assert_response
from common.template import render_case


MESSAGE_CASES = load_enabled_document_cases("testcases/docs/message.yaml")
USER_INFO_CASES = load_enabled_document_cases("testcases/docs/user_info.yaml")
USER_DETAIL_CASE = next(case for case in USER_INFO_CASES if case["id"] == "get_account_details")
MESSAGE_CASE_MAP = {case["id"]: case for case in MESSAGE_CASES}


@pytest.mark.smoke
@pytest.mark.parametrize(
    "case_id",
    [case["id"] for case in MESSAGE_CASES],
    ids=[case.get("name", case["id"]) for case in MESSAGE_CASES],
)
def test_Message(api_calls, env_config, api_context, case_id):
    case = MESSAGE_CASE_MAP[case_id]
    set_case_meta(case.get("name", case["id"]), feature=case["document"], story=case.get("name"))

    context = api_context
    sender_uuid = context.get("account_uuid") or get_current_user_uuid(api_calls, env_config, context)
    receiver_uuid = env_config["text_message_receiver_uuid"]
    text = message_text(100)
    conversation_type = "1"
    conversation_id = f"{sender_uuid}|{conversation_type}|{receiver_uuid}"
    context.update(
        {
            "conversation_id": conversation_id,
            "from_uuid": sender_uuid,
            "to_uuid": receiver_uuid,
            "message_text": text,
        }
    )

    rendered_case = render_case(case, context)
    try:
        response, actual_conversation_id = send_text_message(
            from_uuid=sender_uuid,
            to_uuid=receiver_uuid,
            text=text,
            conversation_type=conversation_type,
        )
    except AssertionError as error:
        record_not_sent_api_step(
            rendered_case,
            status="config_missing",
            reason=str(error),
            dependency="NETEASE_APP_KEY/NETEASE_APP_SECRET",
        )
        raise
    record_api_step(rendered_case, response)

    body = assert_netease_response(
        response,
        expected_sender_id=sender_uuid,
        expected_receiver_id=receiver_uuid,
        expected_text=text,
        expected_msg=rendered_case.get("expect", {}).get("business_msg"),
    )
    data = body.get("data", {})
    attach_json(
        "消息关联数据",
        {
            "send_api_called": True,
            "sender_uuid_source": "用户详情.body.data.uuid",
            "sender_uuid": sender_uuid,
            "receiver_uuid_source": "config/env.yaml.text_message_receiver_uuid",
            "receiver_uuid": receiver_uuid,
            "conversation_type": conversation_type,
            "conversation_id": actual_conversation_id,
            "message_length": len(text),
            "business_code": body.get("code", body.get("status")),
            "business_msg": body.get("msg"),
            "netease_sender_id": data.get("sender_id"),
            "netease_receiver_id": data.get("receiver_id"),
            "netease_message_type": data.get("message_type"),
            "netease_message_server_id": data.get("message_server_id"),
        },
    )


def get_current_user_uuid(api_calls, env_config, context):
    rendered_case = render_case(USER_DETAIL_CASE, context)
    response = api_calls.execute(rendered_case)
    record_api_step(rendered_case, response)

    body = assert_response(response, rendered_case, env_config, context)
    from_uuid = body.get("data", {}).get("uuid")
    assert from_uuid, body
    context["account_uuid"] = from_uuid
    return from_uuid
