from typing import Any


def get_by_path(data: Any, path: str) -> Any:
    return _get_by_keys(data, path.split("."))


def _get_by_keys(current: Any, keys: list[str]) -> Any:
    if not keys:
        return current

    key = keys[0]
    rest = keys[1:]

    if key == "*":
        if isinstance(current, list):
            values = [_get_by_keys(item, rest) for item in current]
            return [value for value in values if value is not None]
        if isinstance(current, dict):
            values = [_get_by_keys(item, rest) for item in current.values()]
            return [value for value in values if value is not None]
        return None

    if isinstance(current, dict) and key in current:
        return _get_by_keys(current[key], rest)

    if isinstance(current, list) and key.isdigit():
        index = int(key)
        if 0 <= index < len(current):
            return _get_by_keys(current[index], rest)
        return None

    return None
