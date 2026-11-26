from functools import lru_cache
from pathlib import Path
from typing import Any

from common.yaml_loader import load_yaml

HEADER_REFS_PATH = Path(__file__).resolve().parents[1] / "testcases/shared/app_headers.yaml"


@lru_cache
def load_header_refs() -> dict[str, dict[str, Any]]:
    return load_yaml(HEADER_REFS_PATH) or {}


def apply_header_ref(request: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(request, dict):
        return request

    ref_name = request.pop("headers_ref", None)
    if not ref_name:
        return request

    refs = load_header_refs()
    if ref_name not in refs:
        raise KeyError(f"未知 headers_ref: {ref_name}")

    request["headers"] = {**refs[ref_name], **(request.get("headers") or {})}
    request.setdefault("replace_headers", True)
    return request
