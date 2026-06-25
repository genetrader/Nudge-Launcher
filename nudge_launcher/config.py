from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


APP_DIR = Path(os.environ.get("USERPROFILE") or Path.home()) / ".nudge-launcher"
CONFIG_PATH = APP_DIR / "config.json"


def _default_generated_dir() -> str:
    return str(APP_DIR / "generated")


def _default_watchdog_root() -> str:
    return ""


@dataclass
class NudgeConfig:
    enabled: bool = True
    mode: str = "console"
    loop_guard: bool = True
    watchdog_root: str = field(default_factory=_default_watchdog_root)
    poll_seconds: int = 10
    quiet_seconds: int = 8
    recent_hold_seconds: int = 45


@dataclass
class ApiProvider:
    id: str
    name: str
    base_url: str
    api_key_envs: list[str] = field(default_factory=list)
    provider_type: str = "openai-compatible"
    default_context_window: int = 131072


@dataclass
class ModelEntry:
    id: str
    name: str
    model_id: str
    endpoint: str
    source: str = "local"
    api_provider_id: str = ""
    context_window: int = 131072
    max_tokens: int = 4096
    nudge: NudgeConfig = field(default_factory=NudgeConfig)
    tags: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class HarnessDefinition:
    id: str
    name: str
    label: str
    command_template: str
    working_dir: str = ""
    known: bool = True
    session_root_hint: str = ""
    supports_nudge: bool = True
    env: dict[str, str] = field(default_factory=dict)


@dataclass
class LauncherSettings:
    generated_dir: str = field(default_factory=_default_generated_dir)
    default_harness_id: str = "pi"
    scan_hosts: list[str] = field(default_factory=lambda: ["127.0.0.1", "192.168.1.127", "192.168.1.159"])
    scan_ports: list[int] = field(default_factory=lambda: [8000, 8001, 8080, 8081, 8088, 8891, 8893, 8895])


@dataclass
class LauncherConfig:
    settings: LauncherSettings = field(default_factory=LauncherSettings)
    api_providers: list[ApiProvider] = field(default_factory=list)
    models: list[ModelEntry] = field(default_factory=list)
    harnesses: list[HarnessDefinition] = field(default_factory=list)


def default_harnesses() -> list[HarnessDefinition]:
    return [
        HarnessDefinition(
            id="pi",
            name="Pi",
            label="Pi",
            command_template='pi --provider "{provider}" --model "{model_id}" {extra_args}',
            session_root_hint="%USERPROFILE%/.pi/agent/launcher-profiles/{profile}/sessions",
            supports_nudge=True,
        ),
        HarnessDefinition(
            id="omp",
            name="Oh My Pi",
            label="OMP",
            command_template='omp --model "{provider}/{model_id}" {extra_args}',
            session_root_hint="%USERPROFILE%/.omp/agent/launcher-profiles/{profile}/sessions",
            supports_nudge=True,
        ),
        HarnessDefinition(
            id="codex",
            name="Codex CLI",
            label="Cdx",
            command_template='codex --model "{model_id}" {extra_args}',
            supports_nudge=False,
        ),
        HarnessDefinition(
            id="openclaude",
            name="OpenClaude",
            label="OC",
            command_template='openclaude --provider openai --model "{model_id}" {extra_args}',
            session_root_hint="%USERPROFILE%/.openclaude/projects",
            supports_nudge=True,
        ),
        HarnessDefinition(
            id="opencode",
            name="OpenCode",
            label="Opc",
            command_template='opencode --model "{model_id}" {extra_args}',
            supports_nudge=True,
        ),
        HarnessDefinition(
            id="aider",
            name="Aider",
            label="Adr",
            command_template='aider --model "{model_id}" {extra_args}',
            supports_nudge=False,
        ),
    ]


def default_config() -> LauncherConfig:
    return LauncherConfig(
        api_providers=[
            ApiProvider(
                id="openai",
                name="OpenAI",
                base_url="https://api.openai.com/v1",
                api_key_envs=["OPENAI_API_KEY"],
                default_context_window=400000,
            )
        ],
        harnesses=default_harnesses(),
    )


def load_config(path: Path = CONFIG_PATH) -> LauncherConfig:
    if not path.exists():
        cfg = default_config()
        save_config(cfg, path)
        return cfg
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    return config_from_dict(raw)


def save_config(config: LauncherConfig, path: Path = CONFIG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(config), indent=2), encoding="utf-8")


def config_from_dict(raw: dict[str, Any]) -> LauncherConfig:
    settings = LauncherSettings(**raw.get("settings", {}))
    providers = [ApiProvider(**item) for item in raw.get("api_providers", [])]
    models = []
    for item in raw.get("models", []):
        nudge_raw = item.get("nudge") or {}
        model_raw = {**item, "nudge": NudgeConfig(**nudge_raw)}
        models.append(ModelEntry(**model_raw))
    harnesses = [HarnessDefinition(**item) for item in raw.get("harnesses", [])]
    if not harnesses:
        harnesses = default_harnesses()
    return LauncherConfig(settings=settings, api_providers=providers, models=models, harnesses=harnesses)


def upsert_model(config: LauncherConfig, model: ModelEntry) -> None:
    for index, existing in enumerate(config.models):
        if existing.id == model.id:
            config.models[index] = model
            return
    config.models.append(model)


def upsert_api_provider(config: LauncherConfig, provider: ApiProvider) -> None:
    for index, existing in enumerate(config.api_providers):
        if existing.id == provider.id:
            config.api_providers[index] = provider
            return
    config.api_providers.append(provider)


def upsert_harness(config: LauncherConfig, harness: HarnessDefinition) -> None:
    for index, existing in enumerate(config.harnesses):
        if existing.id == harness.id:
            config.harnesses[index] = harness
            return
    config.harnesses.append(harness)


def remove_api_provider(config: LauncherConfig, provider_id: str) -> bool:
    before = len(config.api_providers)
    config.api_providers = [p for p in config.api_providers if p.id != provider_id]
    return len(config.api_providers) != before


def remove_harness(config: LauncherConfig, harness_id: str) -> bool:
    before = len(config.harnesses)
    config.harnesses = [h for h in config.harnesses if h.id != harness_id]
    if config.settings.default_harness_id == harness_id:
        config.settings.default_harness_id = config.harnesses[0].id if config.harnesses else ""
    return len(config.harnesses) != before


def slugify(value: str) -> str:
    allowed = []
    for char in value.lower():
        if char.isalnum():
            allowed.append(char)
        elif char.isspace() or char in {".", "-", "_", ":", "/"}:
            allowed.append("-")
    slug = "".join(allowed).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug or "model"
