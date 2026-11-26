from typing import Any

from api.base_client import BaseClient


class Endpoint:
    def __init__(self, client: BaseClient, env_config: dict[str, Any] | None = None):
        self.client = client
        self.env_config = env_config or {}

    def call(self, case: dict[str, Any]):
        request = case.get("request", {})
        base_url = request.get("base_url")
        service = request.get("service")
        if service:
            base_url = self.env_config.get("services", {}).get(service, {}).get("base_url", base_url)

        return self.client.request(
            request["method"],
            request["path"],
            base_url=base_url,
            headers=request.get("headers"),
            params=request.get("params"),
            json=request.get("json"),
            replace_headers=request.get("replace_headers", False),
            retry_transport=request.get("retry_transport", True),
        )
