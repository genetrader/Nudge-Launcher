# Nudge Launcher

Nudge Launcher is a customizable Windows-first launcher for local and API-backed coding models. It combines:

- model/API endpoint management
- known and custom harness launchers
- per-model nudge watchdog toggles
- loop-guard nudges for long-running local model sessions
- lightweight endpoint discovery

The goal is to replace hardcoded launcher scripts with a configuration-driven app that users can extend without editing Python.

## Current Build Status

This repo is the clean rewrite scaffold. The first working slice includes:

- a typed JSON config model
- default known harness definitions
- model-level `nudge.enabled` toggle
- endpoint probing for OpenAI-compatible `/v1/models`
- batch command rendering for known and custom harnesses
- a minimal Tkinter UI for viewing models/harnesses and adding endpoints
- bundled watchdog core from Pi-Nudge-Watchdog, including loop-guard nudges

## Configuration

User config lives at:

```text
%USERPROFILE%\.nudge-launcher\config.json
```

The config is designed around four objects:

- `api_providers`: OpenAI-compatible cloud/API providers with API key env vars.
- `models`: local or API models, each with endpoint/model/context and nudge settings.
- `harnesses`: known or custom command templates.
- `settings`: launch directory, generated script directory, and discovery defaults.

Each model can decide whether the watchdog launches with it:

```json
{
  "id": "deepseek-v4-flash",
  "name": "DeepSeek V4 Flash",
  "endpoint": "http://192.168.1.127:8000",
  "model_id": "deepseek-v4-flash",
  "context_window": 1000000,
  "nudge": {
    "enabled": true,
    "mode": "console",
    "loop_guard": true
  }
}
```

## Development

Run tests:

```powershell
python -m unittest discover -s tests -v
```

Launch the UI:

```powershell
python -m nudge_launcher.app
```

Use the CLI:

```powershell
python -m nudge_launcher.cli init
python -m nudge_launcher.cli scan --endpoint http://127.0.0.1:8000
python -m nudge_launcher.cli render --model deepseek-v4-flash --harness pi
```
