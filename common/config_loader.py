import os
import re
from pathlib import Path
from typing import Any

from common.yaml_loader import load_yaml


ENV_PATTERN = re.compile(r"^\$\{(?P<name>[A-Z0-9_]+)(?::(?P<default>.*))?\}$")


def resolve_env(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: resolve_env(item) for key, item in value.items()}
    if isinstance(value, list):
        return [resolve_env(item) for item in value]
    if not isinstance(value, str):
        return value

    matched = ENV_PATTERN.match(value)
    if not matched:
        return value

    name = matched.group("name")
    default = matched.group("default")
    return os.getenv(name, default or "")


def load_env_config(config_path: str | Path = "config/env.yaml", env_name: str | None = None) -> dict[str, Any]:
    raw = load_yaml(config_path)
    selected_env = env_name or os.getenv("API_TEST_ENV") or raw["default"]
    if selected_env not in raw["envs"]:
        raise ValueError(f"未知测试环境: {selected_env}")

    env_config = {
        **raw.get("common", {}),
        **raw["envs"][selected_env],
        "name": selected_env,
    }
    env_config = resolve_env(env_config)
    validate_env_config(env_config)
    return env_config


def validate_env_config(env_config: dict[str, Any]) -> None:
    required_fields = ("base_url", "z_user_agent", "z_app_info", "z_web_frame_ver", "z_service_name")
    missing_fields = [field for field in required_fields if not env_config.get(field)]
    if missing_fields:
        raise ValueError(f"环境配置缺少必填字段: {', '.join(missing_fields)}")
