"""Tiny HTTP layer on the standard library, so the prototype needs no installs."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Protocol

USER_AGENT = "research-radar/0.1 (+prototype)"

Headers = dict[str, str]


class Client(Protocol):
    """What the sources need from a client. `HttpClient` and `FixtureClient` both fit."""

    def get_text(self, url: str, headers: Headers | None = None) -> str: ...

    def get_json(self, url: str, headers: Headers | None = None) -> Any: ...

    def post_json(self, url: str, payload: dict[str, Any]) -> None: ...


class HttpError(Exception):
    def __init__(self, url: str, status: int, message: str = "") -> None:
        super().__init__(f"HTTP {status} for {url} {message}".strip())
        self.url = url
        self.status = status


class RateLimited(HttpError):
    pass


class HttpClient:
    """Real network client. Adds a GitHub token when GITHUB_TOKEN is set."""

    def __init__(self, github_token: str | None = None, timeout: float = 20.0) -> None:
        self.github_token = (
            github_token if github_token is not None else os.environ.get("GITHUB_TOKEN")
        )
        self.timeout = timeout

    def _headers(self, url: str, extra: Headers | None) -> Headers:
        headers: Headers = {"User-Agent": USER_AGENT}
        if url.startswith("https://api.github.com"):
            headers["Accept"] = "application/vnd.github+json"
            headers["X-GitHub-Api-Version"] = "2022-11-28"
            if self.github_token:
                headers["Authorization"] = f"Bearer {self.github_token}"
        if extra:
            headers.update(extra)
        return headers

    def get_text(self, url: str, headers: Headers | None = None) -> str:
        last_error: Exception | None = None
        for attempt in range(2):
            req = urllib.request.Request(url, headers=self._headers(url, headers))
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return resp.read().decode("utf-8", errors="replace")
            except urllib.error.HTTPError as err:
                remaining = err.headers.get("X-RateLimit-Remaining") if err.headers else None
                if err.code in (403, 429) and (remaining == "0" or err.code == 429):
                    raise RateLimited(
                        url, err.code, "(rate limited; set GITHUB_TOKEN to raise the limit)"
                    ) from err
                if err.code >= 500 and attempt == 0:
                    last_error = err
                    time.sleep(2)
                    continue
                raise HttpError(url, err.code) from err
            except urllib.error.URLError as err:
                last_error = err
                if attempt == 0:
                    time.sleep(2)
                    continue
        raise HttpError(url, 0, f"({last_error})")

    def get_json(self, url: str, headers: Headers | None = None) -> Any:
        return json.loads(self.get_text(url, headers))

    def post_json(self, url: str, payload: dict[str, Any]) -> None:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=data, headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=self.timeout):
            pass
