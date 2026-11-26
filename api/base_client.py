from typing import Any
from urllib.parse import urljoin, urlparse

import requests

from common.allure_report import record_transport_error


def is_retryable_transport_error(error: requests.RequestException) -> bool:
    return isinstance(error, requests.exceptions.ReadTimeout) or (
        isinstance(error, requests.exceptions.SSLError)
        and "UNEXPECTED_EOF_WHILE_READING" in str(error)
    )


class BaseClient:
    def __init__(self, base_url: str, timeout: int = 15, verify_ssl: bool = True, headers: dict[str, str] | None = None):
        self.base_url = base_url.rstrip("/") + "/"
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update(headers or {})

    def request(
        self,
        method: str,
        path: str,
        *,
        base_url: str | None = None,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json: Any = None,
        replace_headers: bool = False,
        retry_transport: bool = True,
    ) -> requests.Response:
        if urlparse(path).scheme:
            url = path
        else:
            selected_base_url = (base_url or self.base_url).rstrip("/") + "/"
            url = urljoin(selected_base_url, path.lstrip("/"))

        if replace_headers:
            session = requests.Session()
            session.trust_env = False
        else:
            session = self.session

        for attempt in range(2):
            try:
                return session.request(
                    method=method.upper(),
                    url=url,
                    headers=headers,
                    params=params,
                    json=json,
                    timeout=self.timeout,
                    verify=self.verify_ssl,
                )
            except requests.RequestException as exc:
                if attempt or not retry_transport or not is_retryable_transport_error(exc):
                    prepared = exc.request
                    if prepared is None:
                        prepared = session.prepare_request(requests.Request(
                            method=method.upper(), url=url, headers=headers, params=params, json=json,
                        ))
                    record_transport_error(prepared, exc, attempt=attempt + 1)
                    raise
