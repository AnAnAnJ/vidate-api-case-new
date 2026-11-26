import pytest

from api.base_client import BaseClient
from api.endpoint import Endpoint
from calls.api_calls import ApiCalls
from common.account_ready import ensure_account_ready
from common.auth_session import build_auth_state, ensure_login, ensure_onboarded
from common.config_loader import load_env_config


MODULE_ORDER = {
    "test_auth_flow.py": 10,
    "test_user_info.py": 20,
    "test_goods_config.py": 30,
    "test_Discover.py": 40,
    "test_Message.py": 50,
    "test_ReportBlock.py": 60,
}


def pytest_collection_modifyitems(items):
    items.sort(key=lambda item: (MODULE_ORDER.get(item.path.name, 100), item.location[1]))


@pytest.fixture(scope="session")
def env_config():
    return load_env_config()


@pytest.fixture(scope="session")
def api_calls(env_config):
    client = BaseClient(
        base_url=env_config["base_url"],
        timeout=env_config.get("timeout", 15),
        verify_ssl=env_config.get("verify_ssl", True),
        headers=env_config.get("headers", {}),
    )
    return ApiCalls(Endpoint(client, env_config))


@pytest.fixture(scope="session")
def auth_state(env_config):
    return build_auth_state(env_config)


@pytest.fixture(scope="session")
def auth_context(api_calls, env_config, auth_state):
    return ensure_login(api_calls, env_config, auth_state, record_report=False)


@pytest.fixture(scope="session")
def onboarded_context(api_calls, env_config, auth_state):
    return ensure_onboarded(api_calls, env_config, auth_state, record_report=False)


@pytest.fixture(scope="session")
def account_ready_context(api_calls, env_config, auth_state):
    return ensure_account_ready(api_calls, env_config, auth_state)


@pytest.fixture(scope="session")
def api_context(account_ready_context):
    return account_ready_context


@pytest.fixture(scope="session")
def case_run_state():
    return {}


@pytest.fixture(scope="session")
def flow_states():
    return {}
