#!/usr/bin/env python3
"""Read-only inventory of WebFactory tools, skills, versions, and fallbacks."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path


TOOLS = {
    "python3": ("python3", ["--version"]),
    "node": ("node", ["--version"]),
    "git": ("git", ["--version"]),
    "gh": ("gh", ["--version"]),
    "opencode": ("opencode", ["--version"]),
    "codex": ("codex", ["--version"]),
    "playwright": ("playwright", ["--version"]),
    "google-chrome": ("google-chrome", ["--version"]),
    "chromium": ("chromium", ["--version"]),
    "firefox": ("firefox", ["--version"]),
    "lighthouse": ("lighthouse", ["--version"]),
    "axe": ("axe", ["--version"]),
}
DEFAULT_SKILL_DIRS = (
    "~/.agents/skills",
    "~/.config/opencode/skills",
    "~/.claude/skills",
    "~/.cursor/skills",
)
PROJECT_SKILL_DIRS = (".agents/skills", ".opencode/skills", ".claude/skills", ".cursor/skills")
SKILL_ALIASES = {
    "rea": {"rea", "reverse-engineer-anything"},
    "taste": {"taste", "design-taste-frontend"},
}


def parse_skill_metadata(content):
    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    try:
        end = next(i for i, line in enumerate(lines[1:], 1) if line.strip() == "---")
    except StopIteration:
        return {}
    metadata = {}
    for line in lines[1:end]:
        key, separator, value = line.partition(":")
        if separator and key.strip() in {"name", "version"}:
            metadata[key.strip()] = value.strip().strip("\"'")
    return metadata


def scan_skill_dirs(roots):
    skills = []
    seen = set()
    for root in roots:
        directory = Path(root).expanduser()
        if not directory.is_dir():
            continue
        directory = directory.resolve()
        manifests = []
        if (directory / "SKILL.md").is_file():
            manifests.append(directory / "SKILL.md")
        manifests.extend(directory.glob("*/SKILL.md"))
        for manifest in sorted(set(manifests)):
            try:
                resolved = manifest.resolve(strict=True)
            except (OSError, RuntimeError):
                continue
            identity = str(resolved)
            if identity in seen or not resolved.is_file():
                continue
            seen.add(identity)
            try:
                content = resolved.read_text(encoding="utf-8")
                fingerprint = hashlib.sha256(resolved.read_bytes()).hexdigest()
            except (OSError, UnicodeError):
                continue
            metadata = parse_skill_metadata(content)
            skills.append(
                {
                    "name": metadata.get("name") or manifest.parent.name,
                    "version": metadata.get("version", "not declared"),
                    "path": str(manifest.parent),
                    "sha256": fingerprint,
                }
            )
    return sorted(skills, key=lambda skill: (skill["name"].casefold(), skill["path"]))


def probe_tool(name):
    if name not in TOOLS:
        raise ValueError("Tool is not in the read-only allowlist: {}".format(name))
    executable, args = TOOLS[name]
    path = shutil.which(executable)
    if not path:
        return {"available": False, "version": None}
    try:
        result = subprocess.run(
            [path] + args,
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        version = (result.stdout or result.stderr).strip().splitlines()
        return {
            "available": True,
            "version": version[0] if version else "version unavailable",
        }
    except (OSError, subprocess.TimeoutExpired):
        return {"available": True, "version": "probe failed"}


def _available(value):
    return value.get("available", False) if isinstance(value, dict) else bool(value)


def fallbacks_for(tools, skills):
    names = {name.casefold().replace("_", "-") for name in skills}
    fallbacks = []

    def add(capability, reason, alternative):
        fallbacks.append(
            {
                "capability": capability,
                "reason": reason,
                "fallback": alternative,
            }
        )

    browser = _available(tools.get("playwright")) and any(
        _available(tools.get(name))
        for name in ("google-chrome", "chromium", "firefox")
    )
    if not browser:
        add(
            "browser_qa",
            "Playwright or a supported browser is unavailable.",
            "Record browser checks as NOT RUN; use only the available manual review.",
        )
    if not _available(tools.get("axe")):
        add(
            "accessibility",
            "The axe command is unavailable.",
            "Run keyboard, focus, semantic, and contrast checks manually; do not claim an automated scan.",
        )
    if not _available(tools.get("lighthouse")):
        add(
            "performance",
            "Lighthouse is unavailable.",
            "Record lab performance as NOT RUN; inspect assets and browser behavior without inventing scores.",
        )
    if not names.intersection(SKILL_ALIASES["rea"]):
        add(
            "benchmarking",
            "REA is unavailable.",
            "Compare three permitted reference sites manually and record observed patterns.",
        )
    if not any(name in names for name in ("ui-ux-pro-max", "uiux-pro-max")):
        add(
            "design_system",
            "UI/UX Pro Max is unavailable.",
            "Write the canonical design system from the brief, references, and project constraints.",
        )
    if not names.intersection(SKILL_ALIASES["taste"]):
        add(
            "implementation",
            "Taste is unavailable.",
            "Implement in the existing project stack and record the actual tools used.",
        )
    if "impeccable" not in names:
        add(
            "refinement",
            "Impeccable is unavailable.",
            "Perform a documented manual critique against the canonical design and QA checklist.",
        )
    return fallbacks


def inventory(skill_dirs=None):
    project_root = Path.cwd()
    directories = list(skill_dirs or [Path(path).expanduser() for path in DEFAULT_SKILL_DIRS])
    directories.extend(project_root / path for path in PROJECT_SKILL_DIRS)
    tools = {name: probe_tool(name) for name in TOOLS}
    skills = scan_skill_dirs(directories)
    skill_names = {item["name"].casefold().replace("_", "-") for item in skills}
    return {
        "read_only": True,
        "tools": tools,
        "skills": skills,
        "capabilities": {
            "rea": {
                "manifest_found": bool(skill_names.intersection(SKILL_ALIASES["rea"])),
                "runtime": "not checked",
            },
            "taste": {
                "manifest_found": bool(skill_names.intersection(SKILL_ALIASES["taste"])),
                "runtime": "not checked",
            },
        },
        "fallbacks": fallbacks_for(tools, [item["name"] for item in skills]),
    }


def relevant_skill_summary(skills):
    relevant = {
        "rea",
        "reverse-engineer-anything",
        "ui-ux-pro-max",
        "uiux-pro-max",
        "taste",
        "design-taste-frontend",
        "impeccable",
        "webfactory",
    }
    grouped = {}
    for skill in skills:
        name = skill["name"]
        if name.casefold() not in relevant:
            continue
        key = (name.casefold(), skill["version"])
        group = grouped.setdefault(
            key,
            {
                "name": name,
                "version": skill["version"],
                "manifests": 0,
                "fingerprints": set(),
            },
        )
        group["manifests"] += 1
        group["fingerprints"].add(skill["sha256"])
    return sorted(grouped.values(), key=lambda group: (group["name"].casefold(), group["version"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skill-dir",
        action="append",
        type=Path,
        help="additional skills directory (repeatable)",
    )
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)
    directories = [Path(path).expanduser() for path in DEFAULT_SKILL_DIRS]
    if args.skill_dir:
        directories.extend(args.skill_dir)
    result = inventory(directories)
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print("Read-only preflight; no installs or network requests.")
    for name, tool in result["tools"].items():
        state = "available" if tool["available"] else "missing"
        version = " ({})".format(tool["version"]) if tool["version"] else ""
        print("Tool {}: {}{}".format(name, state, version))
    for skill in relevant_skill_summary(result["skills"]):
        print(
            "Skill {}: version {}; {} manifests, {} content fingerprints".format(
                skill["name"],
                skill["version"],
                skill["manifests"],
                len(skill["fingerprints"]),
            )
        )
    for capability, status in result["capabilities"].items():
        print(
            "Capability {}: manifest {}; runtime {}".format(
                capability.upper(),
                "found" if status["manifest_found"] else "not found",
                status["runtime"],
            )
        )
    for fallback in result["fallbacks"]:
        print(
            "Fallback {}: {}".format(
                fallback["capability"], fallback["fallback"]
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
