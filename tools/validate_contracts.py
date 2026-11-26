import copy
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from common.auth_session import build_auth_state
from common.config_loader import load_env_config
from common.header_refs import apply_header_ref
from common.template import render_value
from common.yaml_loader import load_yaml


EXPECTED_Z_USER_AGENTS = {
    "test": "vola/1.0.2 iOS/18.7 (vola/1.0.2 iOS/0.0.1 (iPhone14,7))",
    "staging": "omesv/1.0.2 iOS/18.7 (omesv/1.0.2 iOS/0.0.1 (iPhone14,7))",
    "prod": "sprig/1.0.2 iOS/18.7 (sprig/1.0.2 iOS/0.0.1 (iPhone14,7))",
}
EXPECTED_Z_APP_INFOS = {
    "test": "bundle_id=com.vola.net;version=1.0.5;build=1",
    "staging": "bundle_id=com.flower.sprig.record;version=1.0.5;build=1",
    "prod": "bundle_id=com.flower.sprig.record;version=1.0.5;build=1",
}
REQUIRED_HEADER_NAMES = {
    "Z-User-Agent",
    "Z-App-Info",
    "Z-Web-Frame-Ver",
    "Z-Service-Name",
    "Z-Client-Id",
    "Z-Lon",
    "Z-Lat",
    "Z-Timezone",
    "Z-Language",
    "User-Agent",
}


def check_each_env_uses_expected_z_user_agent():
    for env_name, expected_user_agent in EXPECTED_Z_USER_AGENTS.items():
        env_config = load_env_config(PROJECT_ROOT / "config/env.yaml", env_name)
        assert env_config["z_user_agent"] == expected_user_agent


def check_each_env_uses_expected_z_app_info():
    for env_name, expected_app_info in EXPECTED_Z_APP_INFOS.items():
        env_config = load_env_config(PROJECT_ROOT / "config/env.yaml", env_name)
        assert env_config["z_app_info"] == expected_app_info


def check_yaml_cases_use_exact_ios_header_names():
    yaml_paths = sorted((PROJECT_ROOT / "testcases").rglob("*.yaml"))

    for yaml_path in yaml_paths:
        for request in collect_requests(load_yaml(yaml_path)):
            if not is_app_api_request(request):
                continue

            headers = request["headers"]
            assert "z-user-agent" not in headers
            assert "Z-user-agent" not in headers
            assert "Z-User-agent" not in headers
            assert "Z-User-Agent" in headers

            missing_headers = REQUIRED_HEADER_NAMES - set(headers)
            assert not missing_headers, f"{yaml_path} 缺少 Header: {sorted(missing_headers)}"


def check_auth_state_does_not_read_external_token():
    original_z_auth_token = os.environ.get("Z_AUTH_TOKEN")
    original_account_uuid = os.environ.get("ACCOUNT_UUID")
    os.environ["Z_AUTH_TOKEN"] = "do-not-use-this-token"
    os.environ["ACCOUNT_UUID"] = "do-not-use-this-uuid"
    env_config = load_env_config(PROJECT_ROOT / "config/env.yaml", "test")

    try:
        context = build_auth_state(env_config)["context"]
    finally:
        restore_env("Z_AUTH_TOKEN", original_z_auth_token)
        restore_env("ACCOUNT_UUID", original_account_uuid)

    assert context["auth_token"] is None
    assert context["account_uuid"] is None


def check_sensitive_runtime_variables_do_not_fallback_to_env():
    original_auth_token = os.environ.get("auth_token")
    original_account_uuid = os.environ.get("account_uuid")
    os.environ["auth_token"] = "do-not-use-this-token"
    os.environ["account_uuid"] = "do-not-use-this-uuid"

    try:
        rendered = render_value(
            {
                "token": "${auth_token}",
                "uuid": "${account_uuid}",
                "normal": "${normal_value}",
            },
            {"normal_value": "from-context"},
        )
    finally:
        restore_env("auth_token", original_auth_token)
        restore_env("account_uuid", original_account_uuid)

    assert rendered["token"] == "${auth_token}"
    assert rendered["uuid"] == "${account_uuid}"
    assert rendered["normal"] == "from-context"


def restore_env(name, value):
    if value is None:
        os.environ.pop(name, None)
        return

    os.environ[name] = value


def is_app_api_request(request):
    path = request.get("path", "")
    return path.startswith("/vidate/") or path.startswith("/common/")


def collect_requests(value):
    if isinstance(value, dict):
        request = value.get("request")
        if isinstance(request, dict) and (request.get("headers") or request.get("headers_ref")):
            yield apply_header_ref(copy.deepcopy(request))

        for item in value.values():
            yield from collect_requests(item)

    if isinstance(value, list):
        for item in value:
            yield from collect_requests(item)


def main():
    checks = [
        check_each_env_uses_expected_z_user_agent,
        check_each_env_uses_expected_z_app_info,
        check_yaml_cases_use_exact_ios_header_names,
        check_auth_state_does_not_read_external_token,
        check_sensitive_runtime_variables_do_not_fallback_to_env,
    ]
    for check in checks:
        check()
    print(f"{len(checks)} contract checks passed.")


if __name__ == "__main__":
    main()
