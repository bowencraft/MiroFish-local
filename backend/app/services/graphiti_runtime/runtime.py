from __future__ import annotations

import json
import subprocess
from dataclasses import asdict, is_dataclass
from dataclasses import dataclass

from .native_contract import GraphitiNativeContract
from .sidecar_client import GraphitiSidecarClient

CAMEL_OASIS_NEO4J_VERSION = "5.23.0"
GRAPHITI_MIN_NEO4J_VERSION = "5.26.0"


def resolve_graphiti_dependency_status() -> dict[str, object]:
    return {
        "embedded_supported": False,
        "conflict_detected": True,
        "camel_oasis_neo4j": CAMEL_OASIS_NEO4J_VERSION,
        "graphiti_min_neo4j": GRAPHITI_MIN_NEO4J_VERSION,
        "recommended_mode": "isolated",
        "reason": (
            "camel-oasis pins neo4j==5.23.0, while graphiti-core==0.28.2 requires "
            "neo4j>=5.26.0."
        ),
    }


@dataclass(frozen=True, slots=True)
class GraphitiRuntimeSettings:
    uri: str
    database: str
    llm_model: str
    execution_mode: str = "isolated"
    python_bin: str | None = None
    helper_script: str | None = None
    state_file: str | None = None
    sidecar_url: str | None = None
    sidecar_timeout_seconds: int = 10
    sidecar_healthcheck_enabled: bool = True

    def dependency_status(self) -> dict[str, object]:
        status = resolve_graphiti_dependency_status()
        contract = GraphitiNativeContract.from_settings(self)
        status["execution_mode"] = self.execution_mode
        status["python_bin"] = self.python_bin
        status["helper_script"] = self.helper_script
        status["state_file"] = self.state_file
        status["sidecar_url"] = self.sidecar_url
        status["bridge_ready"] = self.can_execute()
        status["native_contract"] = asdict(contract)
        return status

    def can_execute(self) -> bool:
        if self.execution_mode == "sidecar":
            return bool(self.sidecar_url)
        return self.execution_mode == "isolated" and bool(self.python_bin and self.helper_script)

    def execute(self, payload: dict[str, object]) -> dict[str, object]:
        if not self.can_execute():
            raise RuntimeError("Graphiti isolated runtime is not configured")
        if self.execution_mode == "sidecar":
            action = str(payload.get("action", ""))
            body = dict(payload)
            body.pop("action", None)
            serialized_body = json.loads(
                json.dumps(body, ensure_ascii=False, default=self._json_default)
            )
            return self.sidecar_client().invoke(action, serialized_body)
        result = subprocess.run(
            [self.python_bin, self.helper_script],
            input=json.dumps(payload, ensure_ascii=False, default=self._json_default),
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(result.stdout)

    def _json_default(self, value):
        if is_dataclass(value):
            return asdict(value)
        raise TypeError(f"Object of type {value.__class__.__name__} is not JSON serializable")

    def sidecar_client(self) -> GraphitiSidecarClient:
        if not self.sidecar_url:
            raise RuntimeError("Graphiti sidecar URL is not configured")
        return GraphitiSidecarClient(
            base_url=self.sidecar_url,
            timeout_seconds=self.sidecar_timeout_seconds,
        )
