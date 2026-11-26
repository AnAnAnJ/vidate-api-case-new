from pathlib import Path
from typing import Any

from common.header_refs import apply_header_ref
from common.yaml_loader import load_yaml


def load_document_cases(case_dir: str | Path = "testcases/docs") -> list[dict[str, Any]]:
    root = Path(case_dir)
    cases: list[dict[str, Any]] = []

    if not root.exists():
        return cases

    paths = [root] if root.is_file() else sorted(root.rglob("*.yaml"))

    for path in paths:
        data = load_yaml(path) or {}
        document_name = data.get("document") or path.stem
        for case in data.get("cases", []):
            case["document"] = document_name
            case["source_file"] = str(path)
            request = case.get("request") or {}
            if "web" in case.get("name", "").lower() or "/web/" in request.get("path", ""):
                # Web 用例使用浏览器头，避免原 iOS 显式头覆盖公共配置。
                ref = request.get("headers_ref")
                if ref in {"ios_auth", "ios_login"}:
                    request["headers_ref"] = "web_auth" if ref == "ios_auth" else "web_login"
                    request["headers"] = {
                        key: value for key, value in (request.get("headers") or {}).items()
                        if key.lower() not in {"accept", "content-type"}
                    }
            apply_header_ref(case.get("request"))
            cases.append(case)

    return cases
