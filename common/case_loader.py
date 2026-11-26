from pathlib import Path
from typing import Any

from common.yaml_loader import load_yaml


def load_cases(case_dir: str | Path = "testcases/generated") -> list[dict[str, Any]]:
    root = Path(case_dir)
    cases: list[dict[str, Any]] = []

    for path in sorted(root.rglob("*.yaml")):
        data = load_yaml(path) or {}
        for case in data.get("cases", []):
            case["source_file"] = str(path)
            cases.append(case)

    return cases
