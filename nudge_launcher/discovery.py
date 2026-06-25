from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlparse

from .config import ModelEntry, slugify


@dataclass(frozen=True)
class ProbeResult:
    endpoint: str
    ok: bool
    models: list[ModelEntry]
    error: str = ""


def normalize_endpoint(endpoint: str) -> str:
    endpoint = endpoint.strip().rstrip("/")
    if not endpoint:
        return endpoint
    if not endpoint.startswith(("http://", "https://")):
        endpoint = f"http://{endpoint}"
    if endpoint.endswith("/v1"):
        endpoint = endpoint[:-3]
    return endpoint.rstrip("/")


def probe_openai_models(endpoint: str, timeout: float = 3.0) -> ProbeResult:
    endpoint = normalize_endpoint(endpoint)
    if not endpoint:
        return ProbeResult(endpoint, False, [], "empty endpoint")
    url = f"{endpoint}/v1/models"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = json.loads(response.read().decode("utf-8", "replace"))
    except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return ProbeResult(endpoint, False, [], str(exc))

    items = raw.get("data") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return ProbeResult(endpoint, False, [], "no data[] in /v1/models")

    shared_ctx = raw.get("context_length") or raw.get("max_model_len") or 131072
    models: list[ModelEntry] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        model_id = str(item.get("id") or "").strip()
        if not model_id:
            continue
        meta = item.get("meta") if isinstance(item.get("meta"), dict) else {}
        ctx = (
            item.get("context_length")
            or item.get("max_model_len")
            or meta.get("n_ctx")
            or meta.get("n_ctx_train")
            or shared_ctx
            or 131072
        )
        name = model_id.rsplit("/", 1)[-1]
        models.append(
            ModelEntry(
                id=slugify(f"{urlparse(endpoint).netloc}-{model_id}"),
                name=name,
                model_id=model_id,
                endpoint=endpoint,
                source="local" if endpoint.startswith("http://") else "api",
                context_window=int(ctx),
            )
        )
    return ProbeResult(endpoint, True, models)


def scan_hosts(hosts: list[str], ports: list[int], timeout: float = 0.35) -> list[str]:
    endpoints: list[str] = []
    for host in hosts:
        for port in ports:
            if _port_open(host, port, timeout):
                endpoints.append(f"http://{host}:{port}")
    return endpoints


def _port_open(host: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False

