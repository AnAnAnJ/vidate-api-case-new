from pathlib import Path
from typing import Any

from common.header_refs import apply_header_ref
from common.yaml_loader import load_yaml


def load_flows(flow_dir: str | Path = "testcases/flows") -> list[dict[str, Any]]:
    root = Path(flow_dir)
    flows: list[dict[str, Any]] = []

    if not root.exists():
        return flows

    for path in sorted(root.rglob("*.yaml")):
        data = load_yaml(path) or {}
        for flow in data.get("flows", []):
            flow["source_file"] = str(path)
            for step in flow.get("steps", []):
                apply_header_ref(step.get("request"))
            flows.append(flow)

    return flows
