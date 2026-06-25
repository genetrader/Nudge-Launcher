from __future__ import annotations

import argparse
import sys

from .config import CONFIG_PATH, ApiProvider, HarnessDefinition, ModelEntry, load_config, save_config, upsert_model
from .discovery import probe_openai_models, scan_hosts
from .harness_discovery import find_harness_candidates, harness_from_executable
from .renderer import write_batch


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "init":
        cfg = load_config()
        save_config(cfg)
        print(f"Wrote config: {CONFIG_PATH}")
        return 0
    if args.command == "scan":
        return cmd_scan(args)
    if args.command == "add-endpoint":
        return cmd_add_endpoint(args)
    if args.command == "add-api":
        return cmd_add_api(args)
    if args.command == "add-harness":
        return cmd_add_harness(args)
    if args.command == "find-harnesses":
        return cmd_find_harnesses(args)
    if args.command == "render":
        return cmd_render(args)
    if args.command == "list":
        return cmd_list(args)
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Nudge Launcher")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init")
    sub.add_parser("list")

    scan = sub.add_parser("scan")
    scan.add_argument("--endpoint", action="append", default=[])
    scan.add_argument("--host", action="append", default=[])
    scan.add_argument("--port", type=int, action="append", default=[])

    add = sub.add_parser("add-endpoint")
    add.add_argument("endpoint")
    add.add_argument("--name", default="")
    add.add_argument("--model-id", default="")
    add.add_argument("--no-nudge", action="store_true")

    api = sub.add_parser("add-api")
    api.add_argument("id")
    api.add_argument("--name", default="")
    api.add_argument("--base-url", required=True)
    api.add_argument("--api-key-env", action="append", default=[])
    api.add_argument("--context", type=int, default=131072)

    harness = sub.add_parser("add-harness")
    harness.add_argument("id")
    harness.add_argument("--name", default="")
    harness.add_argument("--template", default="")
    harness.add_argument("--exe", default="")
    harness.add_argument("--folder", default="")
    harness.add_argument("--no-nudge", action="store_true")

    find = sub.add_parser("find-harnesses")
    find.add_argument("folder")

    render = sub.add_parser("render")
    render.add_argument("--model", required=True)
    render.add_argument("--harness", required=True)
    render.add_argument("--launch", action="store_true")
    return parser


def cmd_scan(args: argparse.Namespace) -> int:
    cfg = load_config()
    endpoints = list(args.endpoint)
    if args.host or args.port:
        endpoints.extend(scan_hosts(args.host or cfg.settings.scan_hosts, args.port or cfg.settings.scan_ports))
    if not endpoints:
        endpoints = [f"http://{host}:{port}" for host in cfg.settings.scan_hosts for port in cfg.settings.scan_ports]

    found = 0
    for endpoint in endpoints:
        result = probe_openai_models(endpoint)
        if not result.ok:
            print(f"MISS {endpoint}: {result.error}")
            continue
        for model in result.models:
            upsert_model(cfg, model)
            found += 1
            print(f"FOUND {model.id}: {model.model_id} @ {model.endpoint} ctx={model.context_window}")
    if found:
        save_config(cfg)
        print(f"Saved {found} model(s) to {CONFIG_PATH}")
    return 0


def cmd_add_endpoint(args: argparse.Namespace) -> int:
    cfg = load_config()
    if args.model_id:
        model = ModelEntry(
            id=args.name.lower().replace(" ", "-") if args.name else args.model_id.lower().replace("/", "-"),
            name=args.name or args.model_id,
            model_id=args.model_id,
            endpoint=args.endpoint,
        )
        model.nudge.enabled = not args.no_nudge
        upsert_model(cfg, model)
        save_config(cfg)
        print(f"Added {model.id}")
        return 0

    result = probe_openai_models(args.endpoint)
    if not result.ok:
        print(f"Could not probe endpoint: {result.error}", file=sys.stderr)
        return 1
    for model in result.models:
        if args.name and len(result.models) == 1:
            model.name = args.name
        model.nudge.enabled = not args.no_nudge
        upsert_model(cfg, model)
        print(f"Added {model.id}")
    save_config(cfg)
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    cfg = load_config()
    model = next((m for m in cfg.models if m.id == args.model or m.model_id == args.model), None)
    harness = next((h for h in cfg.harnesses if h.id == args.harness), None)
    if not model:
        print(f"Unknown model: {args.model}", file=sys.stderr)
        return 1
    if not harness:
        print(f"Unknown harness: {args.harness}", file=sys.stderr)
        return 1
    path = write_batch(cfg, model, harness)
    print(path)
    if args.launch:
        from .renderer import launch_batch

        launch_batch(path)
    return 0


def cmd_add_api(args: argparse.Namespace) -> int:
    cfg = load_config()
    provider = ApiProvider(
        id=args.id,
        name=args.name or args.id,
        base_url=args.base_url,
        api_key_envs=args.api_key_env,
        default_context_window=args.context,
    )
    cfg.api_providers = [p for p in cfg.api_providers if p.id != provider.id] + [provider]
    save_config(cfg)
    print(f"Added API provider {provider.id}")
    return 0


def cmd_find_harnesses(args: argparse.Namespace) -> int:
    candidates = find_harness_candidates(args.folder)
    for candidate in candidates:
        print(f"{candidate.harness_id}: {candidate.executable} ({candidate.confidence})")
    if not candidates:
        print("No known harness executables found.")
    return 0


def cmd_add_harness(args: argparse.Namespace) -> int:
    cfg = load_config()
    if args.folder and not args.exe and not args.template:
        candidates = find_harness_candidates(args.folder)
        if not candidates:
            print("No known harness executables found.", file=sys.stderr)
            return 1
        candidate = candidates[0]
        harness = harness_from_executable(args.name or args.id, candidate.executable, supports_nudge=not args.no_nudge)
        harness.id = args.id
    elif args.exe:
        harness = harness_from_executable(args.name or args.id, args.exe, supports_nudge=not args.no_nudge)
        harness.id = args.id
    elif args.template:
        harness = HarnessDefinition(
            id=args.id,
            name=args.name or args.id,
            label=(args.name or args.id)[:4],
            command_template=args.template,
            known=False,
            supports_nudge=not args.no_nudge,
        )
    else:
        print("Provide --template, --exe, or --folder.", file=sys.stderr)
        return 1
    cfg.harnesses = [h for h in cfg.harnesses if h.id != harness.id] + [harness]
    save_config(cfg)
    print(f"Added harness {harness.id}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    print("Models:")
    for model in cfg.models:
        print(f"  {model.id}  {model.model_id}  {model.endpoint}  nudge={'on' if model.nudge.enabled else 'off'}")
    print("Harnesses:")
    for harness in cfg.harnesses:
        print(f"  {harness.id}  {harness.name}  nudge={'yes' if harness.supports_nudge else 'no'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
