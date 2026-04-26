from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen


class GraphitiSidecarClient:
    def __init__(self, *, base_url: str, timeout_seconds: int = 10):
        self._base_url = base_url.rstrip("/") + "/"
        self._timeout_seconds = timeout_seconds

    def healthcheck(self) -> dict[str, object]:
        return self.invoke("health", {})

    def invoke(self, action: str, payload: dict[str, object]) -> dict[str, object]:
        path = "health" if action == "health" else "invoke"
        body = payload if action == "health" else {"action": action, **payload}
        request = Request(
            urljoin(self._base_url, path),
            data=None if action == "health" else json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST" if action != "health" else "GET",
        )
        try:
            with urlopen(request, timeout=self._timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError) as exc:
            raise RuntimeError(f"Graphiti sidecar request failed: {exc}") from exc
