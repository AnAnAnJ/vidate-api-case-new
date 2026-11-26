from typing import Any

from api.endpoint import Endpoint


class ApiCalls:
    def __init__(self, endpoint: Endpoint):
        self.endpoint = endpoint

    def execute(self, case: dict[str, Any]):
        return self.endpoint.call(case)
