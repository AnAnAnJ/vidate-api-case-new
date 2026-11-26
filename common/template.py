import copy
import os
import re
from typing import Any


VARIABLE_PATTERN = re.compile(r"\$\{(?P<name>[A-Za-z_][A-Za-z0-9_]*)\}")
NO_ENV_FALLBACK_VARIABLES = {"auth_token", "account_uuid"}


def resolve_variable(name: str, context: dict[str, Any], original: str) -> Any:
    if name in context:
        return context[name]
    if name in NO_ENV_FALLBACK_VARIABLES:
        return original
    return os.getenv(name, original)


def render_value(value: Any, context: dict[str, Any]) -> Any:
    if isinstance(value, dict):
        return {key: render_value(item, context) for key, item in value.items()}
    if isinstance(value, list):
        return [render_value(item, context) for item in value]
    if not isinstance(value, str):
        return value

    matched = VARIABLE_PATTERN.fullmatch(value)
    if matched:
        name = matched.group("name")
        return resolve_variable(name, context, value)

    return VARIABLE_PATTERN.sub(lambda item: str(resolve_variable(item.group("name"), context, item.group(0))), value)


def render_case(case: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    return render_value(copy.deepcopy(case), context)
