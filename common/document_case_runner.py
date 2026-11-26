import os

from common.allure_report import set_case_meta
from common.case_execution import execute_yaml_case
from common.config_loader import load_env_config
from common.document_case_loader import load_document_cases
from common.random_data import height, intro, nickname
from common.template import render_value


def load_enabled_document_cases(path: str):
    env_name = load_env_config()["name"]
    return [
        case
        for case in load_document_cases(path)
        if case.get("enabled", True)
        and env_name in case.get("enabled_envs", [env_name])
        and all(os.getenv(name) for name in case.get("requires_env_vars", []))
    ]


def document_case_id(case):
    return case["id"]


def build_case_context(auth_context):
    context = dict(auth_context)
    context.update(
        {
            "nickname": nickname(),
            "height": height(),
            "intro": intro(),
        }
    )
    return {
        key: render_value(value, context)
        for key, value in context.items()
    }


def run_document_case(api_calls, env_config, auth_context, case, context=None):
    context = context or build_case_context(auth_context)
    set_case_meta(
        case.get("name", case["id"]),
        feature=case.get("document", "API 自动化"),
        story=case.get("name"),
    )
    execute_yaml_case(
        api_calls,
        env_config,
        case,
        context,
        record_report=True,
        record_meta=False,
        set_meta=None,
    )
