import hashlib
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests


DEFAULT_NETEASE_BASE_URL = "https://open-sg.yunxinapi.com"
PROJECT_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def load_netease_config() -> dict[str, Any]:
    project_env = load_env_file(PROJECT_ENV_FILE)
    app_key = read_config_value("NETEASE_APP_KEY", project_env)
    app_secret = read_config_value("NETEASE_APP_SECRET", project_env)
    base_url = read_config_value("NETEASE_MESSAGE_BASE_URL", project_env, DEFAULT_NETEASE_BASE_URL)
    timeout_ms = read_config_value("NETEASE_MESSAGE_TIMEOUT_MS", project_env, "10000")

    missing = [
        name
        for name, value in {
            "NETEASE_APP_KEY": app_key,
            "NETEASE_APP_SECRET": app_secret,
        }.items()
        if not value
    ]
    if missing:
        raise AssertionError(
            "缺少云信发送文本消息配置："
            f"{', '.join(missing)}。请在项目根目录 .env 或 CI secret/env 中配置。"
        )

    return {
        "base_url": base_url,
        "app_key": app_key,
        "app_secret": app_secret,
        "timeout": int(timeout_ms) / 1000,
        "config_source": "environment" if is_config_from_environment(project_env) else str(PROJECT_ENV_FILE),
    }


def read_config_value(name: str, project_env: dict[str, str], default: str | None = None) -> str | None:
    return os.getenv(name) or project_env.get(name) or default


def is_config_from_environment(project_env: dict[str, str]) -> bool:
    return bool(os.getenv("NETEASE_APP_KEY") and os.getenv("NETEASE_APP_SECRET")) or not project_env


def load_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}

    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue

        key, value = text.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def build_conversation_id(from_uuid: str, conversation_type: str, to_uuid: str) -> str:
    return f"{from_uuid}|{conversation_type}|{to_uuid}"


def build_message_url(base_url: str, conversation_id: str) -> str:
    root = base_url.rstrip("/")
    return f"{root}/im/v2/conversations/{quote(conversation_id, safe='')}/messages"


def build_signed_headers(app_key: str, app_secret: str) -> dict[str, str]:
    cur_time = str(int(time.time()))
    nonce = hashlib.md5(cur_time.encode("utf-8")).hexdigest()
    checksum = hashlib.sha1(f"{app_secret}{nonce}{cur_time}".encode("utf-8")).hexdigest()

    return {
        "AppKey": app_key,
        "Nonce": nonce,
        "CurTime": cur_time,
        "CheckSum": checksum,
        "Content-Type": "application/json; charset=utf-8",
    }


def build_text_message_body(text: str) -> dict[str, Any]:
    return {
        "message": {
            "message_type": 0,
            "text": text,
        },
        "extension": (
            '{"msg_tips_type":"1","strategy_id":"1","apn":"vidate",'
            '"scene":"strategy_auto_reply"}'
        ),
        "message_config": {
            "unread_enabled": True,
        },
        "route_config": {
            "route_enabled": True,
            "route_environment": "vidate_local_lsa",
        },
        "push_config": {
            "push_enabled": True,
            "push_nick_enabled": True,
        },
    }


def send_text_message(from_uuid: str, to_uuid: str, text: str, conversation_type: str = "1") -> tuple[requests.Response, str]:
    config = load_netease_config()
    conversation_id = build_conversation_id(from_uuid, conversation_type, to_uuid)
    url = build_message_url(config["base_url"], conversation_id)
    headers = build_signed_headers(config["app_key"], config["app_secret"])
    body = build_text_message_body(text)

    session = requests.Session()
    session.trust_env = False
    response = session.post(url, headers=headers, json=body, timeout=config["timeout"])
    return response, conversation_id


def assert_netease_response(
    response: requests.Response,
    expected_sender_id: str | None = None,
    expected_receiver_id: str | None = None,
    expected_text: str | None = None,
    expected_msg: str | None = None,
    expected_message_type: int = 0,
) -> dict[str, Any]:
    body = response.json()
    code = str(body.get("code", body.get("status", "")))

    assert response.ok, response.text
    assert code == "200", body
    if expected_msg is not None:
        assert body.get("msg") == expected_msg, {
            "expected_msg": expected_msg,
            "actual_msg": body.get("msg"),
            "response": body,
        }

    data = body.get("data", {})
    if expected_sender_id is not None:
        assert str(data.get("sender_id")) == str(expected_sender_id), {
            "expected_sender_id": expected_sender_id,
            "actual_sender_id": data.get("sender_id"),
            "response": body,
        }
    if expected_receiver_id is not None:
        assert str(data.get("receiver_id")) == str(expected_receiver_id), {
            "expected_receiver_id": expected_receiver_id,
            "actual_receiver_id": data.get("receiver_id"),
            "response": body,
        }
    if expected_text is not None:
        assert data.get("text") == expected_text, {
            "expected_text": expected_text,
            "actual_text": data.get("text"),
            "response": body,
        }
    assert data.get("message_type") == expected_message_type, {
        "expected_message_type": expected_message_type,
        "actual_message_type": data.get("message_type"),
        "response": body,
    }
    return body
