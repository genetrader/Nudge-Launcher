from __future__ import annotations

import os
from pathlib import Path

from .config import HarnessDefinition, LauncherConfig, ModelEntry, slugify
from .discovery import normalize_endpoint


def profile_name(model: ModelEntry, harness: HarnessDefinition) -> str:
    return slugify(f"{harness.id}-{model.id}")


def provider_name(model: ModelEntry) -> str:
    return slugify(f"local-{model.id}")


def render_batch(config: LauncherConfig, model: ModelEntry, harness: HarnessDefinition) -> str:
    provider = provider_name(model)
    profile = profile_name(model, harness)
    generated_dir = Path(config.settings.generated_dir)
    base_url = normalize_endpoint(model.endpoint)
    api_base = f"{base_url}/v1"
    nudge_block = ""
    if model.nudge.enabled and harness.supports_nudge:
        nudge_block = _render_nudge_block(model, profile)

    command = harness.command_template.format(
        provider=provider,
        profile=profile,
        model_id=model.model_id,
        endpoint=api_base,
        base_url=base_url,
        context_window=model.context_window,
        max_tokens=model.max_tokens,
        extra_args="%*",
    )

    env_lines = [
        "@echo off",
        f"title {harness.label} - {profile}",
        "set OPENAI_API_KEY=llamacpp-local",
        f"set OPENAI_BASE_URL={api_base}",
        f"set OPENAI_API_BASE={api_base}",
        f"set NUDGE_LAUNCHER_PROFILE={profile}",
        f"set NUDGE_LAUNCHER_MODEL={model.id}",
    ]
    for key, value in harness.env.items():
        env_lines.append(f"set {key}={value}")

    env = "\r\n".join(env_lines)
    return f"""{env}

if not exist "{generated_dir}" mkdir "{generated_dir}" >nul 2>&1
{nudge_block}
echo.
echo  {harness.name} -> {model.name} @ {model.endpoint}
echo  profile: {profile}
echo  nudge: {"on" if model.nudge.enabled and harness.supports_nudge else "off"}
echo.
{command}
if errorlevel 1 (
    echo.
    echo [{harness.name} exited with code %errorlevel%]
    pause
)
"""


def write_batch(config: LauncherConfig, model: ModelEntry, harness: HarnessDefinition) -> Path:
    out_dir = Path(config.settings.generated_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{harness.id}-{model.id}.bat"
    normalized = render_batch(config, model, harness).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
    path.write_bytes(normalized.encode("ascii", errors="replace"))
    return path


def _render_nudge_block(model: ModelEntry, profile: str) -> str:
    if model.nudge.watchdog_root:
        starter = Path(model.nudge.watchdog_root) / "start-v2-watchdog-elevated.ps1"
    else:
        starter = Path(__file__).resolve().parent / "watchdog" / "start_watchdog_elevated.ps1"
    parent_pid = Path(__file__).resolve().parent / "windows_parent_pid.ps1"
    return f"""
REM Start watchdog for this exact launcher window/profile.
set "PI_LAUNCHER_PID="
for /f %%P in ('powershell -NoProfile -ExecutionPolicy Bypass -File "{parent_pid}"') do set "PI_LAUNCHER_PID=%%P"
if defined PI_LAUNCHER_PID powershell -NoProfile -ExecutionPolicy Bypass -File "{starter}" -Profile "{profile}" -TargetPid "%PI_LAUNCHER_PID%" -InputMode {model.nudge.mode} -PollSeconds {model.nudge.poll_seconds} -QuietSeconds {model.nudge.quiet_seconds} -RecentNudgeHoldSeconds {model.nudge.recent_hold_seconds} >nul 2>&1
"""


def launch_batch(path: Path) -> None:
    os.startfile(str(path))
