"""CLI for the Markdown skill catalogue (rex26-skills).

PRIVATE / Trade-secret per IMUTAVEL ``feedback_ip_protection_rule``.

Inspired by google/skills' ``npx skills add ...`` UX.  Provides:

* ``list``      enumerate all packs and skills in the catalogue.
* ``info``      show frontmatter + rationale + citations for one skill.
* ``validate``  parse all *.md files and verify they load.
* ``tree``      ASCII tree of the skills directory.
* ``run``       render one skill's template against a sample prompt.

The CLI is ADDITIVE: it never modifies existing modules and exits with
non-zero on validation failures so it can gate CI.  Designed as a
standalone module that can be invoked via::

    python -m skills_lab.cli list

No external dependencies.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from skills_lab.registry import (
    Skill,
    SkillRegistry,
    parse_skill_markdown,
)

__all__ = [
    "load_index",
    "discover_packs",
    "cmd_list",
    "cmd_info",
    "cmd_validate",
    "cmd_tree",
    "cmd_run",
    "main",
]


# Default skills directory (under the package).
_HERE = Path(__file__).resolve().parent.parent.parent
_DEFAULT_SKILLS_DIR = _HERE / "skills"


def load_index(skills_dir: Path) -> dict:
    """Load skills/index.json, return empty dict if absent."""
    idx = skills_dir / "index.json"
    if not idx.is_file():
        return {}
    return json.loads(idx.read_text(encoding="utf-8"))


def discover_packs(skills_dir: Path) -> List[dict]:
    """Discover all pack directories.  Falls back to filesystem if no index.

    A pack is any subdirectory of skills_dir that contains at least one *.md.
    """
    if not skills_dir.is_dir():
        return []
    index = load_index(skills_dir)
    if "packs" in index:
        return index["packs"]
    # Fallback: scan filesystem.
    packs: List[dict] = []
    for sub in sorted(skills_dir.iterdir()):
        if sub.is_dir():
            md_files = list(sub.glob("*.md"))
            if md_files:
                packs.append({
                    "id": sub.name,
                    "version": "0.0.0",
                    "category": "unknown",
                    "description": f"Auto-discovered: {len(md_files)} skill(s)",
                    "directory": sub.name,
                    "skills": [p.stem for p in md_files],
                    "empirical_status": "auto",
                    "citations": [],
                })
    return packs


def _print_table(rows: List[List[str]], headers: List[str]) -> None:
    if not rows:
        print("  (no rows)")
        return
    widths = [len(h) for h in headers]
    for r in rows:
        for i, cell in enumerate(r):
            widths[i] = max(widths[i], len(str(cell)))
    line = "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
    print(line)
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(str(c).ljust(widths[i]) for i, c in enumerate(r)))


def cmd_list(skills_dir: Path) -> int:
    packs = discover_packs(skills_dir)
    if not packs:
        print(f"no packs found in {skills_dir}", file=sys.stderr)
        return 1
    print(f"rex26-skills catalogue ({skills_dir})")
    print()
    for p in packs:
        print(f"[{p['id']}]  v{p.get('version', '?')}  ({p.get('category', '?')})")
        print(f"  {p.get('description', '')}")
        skills = p.get("skills", [])
        for sname in skills:
            print(f"    - {sname}")
        status = p.get("empirical_status")
        if status:
            print(f"  status: {status}")
        print()
    return 0


def cmd_info(skills_dir: Path, pack_id: str, skill_name: str) -> int:
    md_path = skills_dir / pack_id / f"{skill_name}.md"
    if not md_path.is_file():
        print(f"skill not found: {md_path}", file=sys.stderr)
        return 1
    text = md_path.read_text(encoding="utf-8")
    skill = parse_skill_markdown(text)
    print(f"skill: {pack_id}/{skill.name}")
    print(f"  priority:    {skill.priority}")
    print(f"  description: {skill.description}")
    print(f"  rules:")
    for rule in skill.match_rules:
        if rule.is_default:
            print(f"    - rule prio={rule.priority}: DEFAULT (catch-all)")
        else:
            cond = ", ".join(f"{k}={v}" for k, v in rule.conditions.items())
            print(f"    - rule prio={rule.priority}: {cond}")
    if skill.citations:
        print(f"  citations:")
        for c in skill.citations:
            print(f"    - {c}")
    if skill.rationale:
        print(f"  rationale:")
        for line in skill.rationale.split("\n"):
            print(f"    {line}")
    print(f"  template ({len(skill.template)} chars, has '{{prompt}}'):")
    print(f"    ---")
    for line in skill.template.split("\n"):
        print(f"    {line}")
    return 0


def cmd_validate(skills_dir: Path) -> int:
    packs = discover_packs(skills_dir)
    if not packs:
        print(f"no packs found in {skills_dir}", file=sys.stderr)
        return 1
    n_total = 0
    n_failed = 0
    failures: List[str] = []
    for p in packs:
        pack_dir = skills_dir / p["directory"]
        if not pack_dir.is_dir():
            failures.append(f"pack '{p['id']}': directory missing ({pack_dir})")
            n_failed += 1
            continue
        for md_path in sorted(pack_dir.glob("*.md")):
            n_total += 1
            try:
                parse_skill_markdown(md_path.read_text(encoding="utf-8"))
            except Exception as e:
                failures.append(f"  {md_path.relative_to(skills_dir)}: {type(e).__name__}: {e}")
                n_failed += 1
    print(f"validated {n_total - n_failed}/{n_total} skill(s)")
    if failures:
        print("FAILURES:")
        for f in failures:
            print(f"  {f}")
        return 1
    return 0


def cmd_tree(skills_dir: Path) -> int:
    if not skills_dir.is_dir():
        print(f"missing: {skills_dir}", file=sys.stderr)
        return 1
    print(f"{skills_dir}")
    for sub in sorted(skills_dir.iterdir()):
        if sub.is_file() and sub.suffix == ".json":
            print(f"|-- {sub.name}")
        elif sub.is_dir():
            print(f"|-- {sub.name}/")
            md_files = sorted(sub.glob("*.md"))
            for i, md in enumerate(md_files):
                marker = "`--" if i == len(md_files) - 1 else "|--"
                print(f"|   {marker} {md.name}")
    return 0


def cmd_run(skills_dir: Path, pack_id: str, skill_name: str, prompt: str) -> int:
    md_path = skills_dir / pack_id / f"{skill_name}.md"
    if not md_path.is_file():
        print(f"skill not found: {md_path}", file=sys.stderr)
        return 1
    skill = parse_skill_markdown(md_path.read_text(encoding="utf-8"))
    print(skill.render(prompt))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="rex26-skills",
        description="CLI for the Markdown skill catalogue.",
    )
    parser.add_argument(
        "--skills-dir", type=Path, default=_DEFAULT_SKILLS_DIR,
        help="Path to skills directory (default: package skills/).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list packs and skills")

    p_info = sub.add_parser("info", help="show one skill in detail")
    p_info.add_argument("pack")
    p_info.add_argument("skill")

    sub.add_parser("validate", help="parse all skills, exit 1 on failure")

    sub.add_parser("tree", help="ASCII tree of skills/")

    p_run = sub.add_parser("run", help="render one skill's template")
    p_run.add_argument("pack")
    p_run.add_argument("skill")
    p_run.add_argument("--prompt", default="<sample prompt here>")

    args = parser.parse_args(argv)

    if args.cmd == "list":
        return cmd_list(args.skills_dir)
    if args.cmd == "info":
        return cmd_info(args.skills_dir, args.pack, args.skill)
    if args.cmd == "validate":
        return cmd_validate(args.skills_dir)
    if args.cmd == "tree":
        return cmd_tree(args.skills_dir)
    if args.cmd == "run":
        return cmd_run(args.skills_dir, args.pack, args.skill, args.prompt)
    return 2


if __name__ == "__main__":
    sys.exit(main())
