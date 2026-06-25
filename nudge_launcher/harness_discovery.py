from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import HarnessDefinition, slugify


KNOWN_HARNESS_EXECUTABLES = {
    "pi": ("pi.cmd", "pi.ps1", "pi.exe", "pi"),
    "omp": ("omp.cmd", "omp.ps1", "omp.exe", "omp"),
    "codex": ("codex.cmd", "codex.ps1", "codex.exe", "codex"),
    "openclaude": ("openclaude.cmd", "openclaude.ps1", "openclaude.exe", "openclaude"),
    "opencode": ("opencode.cmd", "opencode.ps1", "opencode.exe", "opencode"),
    "aider": ("aider.cmd", "aider.ps1", "aider.exe", "aider"),
}


@dataclass(frozen=True)
class HarnessCandidate:
    harness_id: str
    executable: Path
    confidence: str


def find_harness_candidates(folder: str | Path) -> list[HarnessCandidate]:
    root = Path(folder)
    if not root.exists():
        return []
    files = [p for p in root.rglob("*") if p.is_file()]
    by_name = {p.name.lower(): p for p in files}
    candidates: list[HarnessCandidate] = []
    for harness_id, names in KNOWN_HARNESS_EXECUTABLES.items():
        for name in names:
            hit = by_name.get(name.lower())
            if hit:
                candidates.append(HarnessCandidate(harness_id, hit, "exact-name"))
                break
    return candidates


def harness_from_executable(name: str, executable: str | Path, supports_nudge: bool = True) -> HarnessDefinition:
    exe = Path(executable)
    harness_id = slugify(name)
    command = f'"{exe}" --model "{{model_id}}" {{extra_args}}'
    return HarnessDefinition(
        id=harness_id,
        name=name,
        label=name[:4],
        command_template=command,
        working_dir=str(exe.parent),
        known=False,
        supports_nudge=supports_nudge,
    )

