#!/usr/bin/env python3
"""Seed a project with WebFactory documents; never replace existing files."""
import argparse
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parents[1] / "assets" / "project"


def seed(root: Path) -> tuple[list[str], list[str]]:
    root = root.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    created, skipped = [], []
    for src in sorted(TEMPLATES.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(TEMPLATES)
        if rel.name == "gitignore.template":
            rel = rel.with_name(".gitignore")
        dst = root / rel
        # Reject nested symlink paths, including dangling links, rather than
        # accidentally following a project-controlled path outside the root.
        if any(p.is_symlink() for p in (dst, *dst.parents) if p != root and root in p.parents):
            raise ValueError(f"Refusing symlink in template destination: {rel}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            if not dst.is_file():
                raise ValueError(f"Destination is not a regular file: {rel}")
            skipped.append(rel.as_posix())
            continue
        # Exclusive mode also protects a file created between check and write.
        with dst.open("xb") as out:
            out.write(src.read_bytes())
        created.append(rel.as_posix())
    return created, skipped


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project_root", type=Path)
    args = p.parse_args()
    try:
        created, skipped = seed(args.project_root)
    except (OSError, ValueError) as exc:
        p.exit(1, f"WebFactory: {exc}\n")
    print(f"Created {len(created)}; preserved {len(skipped)}")
    for name in created:
        print(f"  NEW  {name}")
    for name in skipped:
        print(f"  KEEP {name}")
    print("Next: complete .webfactory/BRIEF.md; track phase evidence in .webfactory/STATE.json.")


if __name__ == "__main__":
    main()
