"""Dual-mode runtime adapter: native Apify SDK on Apify Cloud, clean local runner offline."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

try:
    from apify import Actor as _ApifyActor  # type: ignore
except ImportError:  # pragma: no cover
    _ApifyActor = None


class ActorRuntime:
    """Unified interface for Apify Actor lifecycle, dataset pushes, KV store, and PPE charging."""

    def __init__(
        self,
        local_input: dict[str, Any] | None = None,
        local_output_path: str | None = None,
        use_apify: bool | None = None,
    ) -> None:
        if use_apify is None:
            use_apify = _ApifyActor is not None and (
                os.environ.get("APIFY_IS_AT_HOME") == "1"
                or bool(os.environ.get("APIFY_TOKEN"))
            )
        self.use_apify = bool(use_apify and _ApifyActor is not None)
        self._local_input = local_input
        self._local_output_path = local_output_path
        self.dataset_items: list[dict[str, Any]] = []
        self.kv_store: dict[str, Any] = {}
        self.charge_ledger: list[dict[str, Any]] = []

    async def __aenter__(self) -> "ActorRuntime":
        if self.use_apify:
            await _ApifyActor.__aenter__()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self.use_apify:
            await _ApifyActor.__aexit__(exc_type, exc, tb)
        elif self._local_output_path:
            out = Path(self._local_output_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(
                json.dumps(self.dataset_items, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

    async def get_input(self) -> dict[str, Any]:
        if self.use_apify:
            return (await _ApifyActor.get_input()) or {}
        if self._local_input is not None:
            return self._local_input
        env_raw = os.environ.get("APIFY_INPUT")
        if env_raw:
            return json.loads(env_raw)
        default_input = Path("storage/key_value_stores/default/INPUT.json")
        if default_input.exists():
            return json.loads(default_input.read_text(encoding="utf-8"))
        return {}

    async def charge(self, event_name: str, count: int = 1) -> dict[str, Any]:
        if count <= 0:
            return {"event_name": event_name, "charged": 0}
        if self.use_apify and hasattr(_ApifyActor, "charge"):
            try:
                res = await _ApifyActor.charge(event_name=event_name, count=count)
                return {"event_name": event_name, "count": count, "result": str(res)}
            except Exception as exc:  # pragma: no cover
                self.log_info(f"Charge skipped/fallback for {event_name}: {exc}")
        entry = {"event_name": event_name, "count": count}
        self.charge_ledger.append(entry)
        return entry

    async def push_data(self, data: dict[str, Any] | list[dict[str, Any]]) -> None:
        items = data if isinstance(data, list) else [data]
        self.dataset_items.extend(items)
        if self.use_apify:
            await _ApifyActor.push_data(data)

    async def set_value(self, key: str, value: Any) -> None:
        self.kv_store[key] = value
        if self.use_apify:
            await _ApifyActor.set_value(key, value)

    def log_info(self, message: str) -> None:
        if self.use_apify and hasattr(_ApifyActor, "log"):
            _ApifyActor.log.info(message)
        else:
            print(f"[INFO] {message}", file=sys.stderr)
