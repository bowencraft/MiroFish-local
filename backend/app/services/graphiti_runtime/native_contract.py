from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GraphitiNativeContract:
    mode: str
    supports_build: bool
    supports_search: bool
    supports_shared_state: bool

    @classmethod
    def from_settings(cls, settings) -> "GraphitiNativeContract":
        build_supported = settings.can_execute()
        return cls(
            mode=settings.execution_mode,
            supports_build=build_supported,
            supports_search=build_supported,
            supports_shared_state=bool(getattr(settings, "state_file", None) or getattr(settings, "sidecar_url", None)),
        )
