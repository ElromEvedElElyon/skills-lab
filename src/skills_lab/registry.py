"""skills.lab — Markdown-based skill catalogue with belief-vector routing.

MIT-licensed (see LICENSE).

Inspired by google/skills (https://github.com/google/skills) and Warp's
"agentic substrate" (https://github.com/warpdotdev/warp): rather than
hardcoding encoder template strings as Python module constants, store
them as discoverable Markdown files with YAML-style frontmatter.

Each skill file:

    ---
    name: <unique skill name>
    priority: <int, lower=tried-first>
    description: <one-liner>
    match:
      rule_K:
        <belief_field>_min: <float>     # threshold rule
        <belief_field>_max: <float>
      rule_L_default: true               # fallback marker
    rationale: |
      <multi-line explanation>
    citations:
      - <commit_sha or arXiv id>
    ---
    <template body, contains {prompt} placeholder>

Why this matters
----------------
- Skills become hot-reloadable without code edit.
- Empirical findings (which-template-wins-where) live next to the
  template body, not buried in encoder_d.py.
- Future PT-MoE / soft-prompt experiments can use the same skill
  catalogue with learned routing.
- Registry can be filtered (e.g. defensive-only, codegen-only)
  without subclassing.

Pure stdlib (yaml is NOT a dependency -- we parse the simple
frontmatter directly with a small regex/split parser to avoid
adding deps).  No network, no I/O at import.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

# skills-lab uses a generic feature dict / object for routing.  Either
# a plain Mapping[str, float] or any object whose attributes match the
# rule keys (e.g. Beliefs with .risk, .urgency, ...).
Beliefs = Any  # protocol-like: getattr(obj, fieldname) OR mapping[fieldname]

__all__ = [
    "Skill",
    "SkillMatchRule",
    "SkillRegistry",
    "parse_skill_markdown",
]


_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)


@dataclass(frozen=True)
class SkillMatchRule:
    """A single belief-vector-matching rule.

    ``priority`` is parsed from the rule key suffix (rule_1 < rule_2 < ...).
    ``conditions`` map e.g. ``{"risk_max": -0.4, "constraint_min": 0.7}``.
    ``is_default`` marks the fallback rule (rule_K_default: true).
    """

    priority: int
    conditions: Mapping[str, float]
    is_default: bool

    def matches(self, belief: Beliefs) -> bool:
        if self.is_default:
            return True
        for key, threshold in self.conditions.items():
            field_name, op = _split_field_op(key)
            if field_name is None:
                continue  # malformed, skip
            # Support both attribute-style (Beliefs-like) and dict-style.
            if isinstance(belief, Mapping):
                value = float(belief.get(field_name, 0.0))
            else:
                value = float(getattr(belief, field_name, 0.0))
            if op == "min" and value < threshold:
                return False
            if op == "max" and value > threshold:
                return False
        return True


def _split_field_op(key: str) -> Tuple[Optional[str], Optional[str]]:
    if key.endswith("_min"):
        return key[:-4], "min"
    if key.endswith("_max"):
        return key[:-4], "max"
    return None, None


@dataclass(frozen=True)
class Skill:
    """A loaded skill: frontmatter metadata + template body."""

    name: str
    description: str
    priority: int
    template: str
    match_rules: Tuple[SkillMatchRule, ...]
    rationale: str = ""
    citations: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Skill.name must be non-empty str")
        if not isinstance(self.template, str):
            raise TypeError("Skill.template must be str")
        if "{prompt}" not in self.template:
            raise ValueError("Skill.template must contain '{prompt}' placeholder")
        if not isinstance(self.priority, int):
            raise TypeError("Skill.priority must be int")

    def render(self, prompt: str) -> str:
        if not isinstance(prompt, str):
            raise TypeError("render expects str prompt")
        return self.template.replace("{prompt}", prompt)

    def matches(self, belief: Beliefs) -> Optional[SkillMatchRule]:
        """Return the first matching rule (sorted by priority asc), or None."""
        for rule in sorted(self.match_rules, key=lambda r: r.priority):
            if rule.matches(belief):
                return rule
        return None


def parse_skill_markdown(text: str) -> Skill:
    """Parse a single skill .md file (frontmatter + body).

    Frontmatter is a simple YAML-ish subset: indented key: value pairs.
    Lists are not supported except for citations (one item per line
    prefixed with ``-``).
    """
    if not isinstance(text, str):
        raise TypeError("parse_skill_markdown expects str")
    m = _FRONTMATTER_RE.match(text)
    if m is None:
        raise ValueError("skill markdown must start with --- frontmatter ---")

    fm_text, body = m.group(1), m.group(2)

    # Parse frontmatter as nested simple YAML.  We accept:
    #   key: value                 (scalar)
    #   key:                       (block scalar continues until dedent)
    #     subkey: value            (nested under key)
    #   key: |
    #     multi-line
    #     text                     (literal block)
    #   key:
    #     - item1
    #     - item2                  (list)
    parsed = _parse_simple_yaml(fm_text)

    name = str(parsed.get("name", "")).strip()
    description = str(parsed.get("description", "")).strip()
    priority = int(parsed.get("priority", 99))
    rationale = str(parsed.get("rationale", "")).strip()
    citations_raw = parsed.get("citations", [])
    citations = tuple(str(c).strip() for c in citations_raw) if isinstance(citations_raw, list) else ()

    match_block = parsed.get("match", {}) or {}
    rules: List[SkillMatchRule] = []
    if isinstance(match_block, dict):
        for rule_name, rule_body in match_block.items():
            # rule_K or rule_K_default
            is_default = rule_name.endswith("_default")
            # extract numeric priority from rule_K[_default]
            digit_match = re.search(r"rule_(\d+)", rule_name)
            rule_priority = int(digit_match.group(1)) if digit_match else 99
            if is_default:
                rules.append(SkillMatchRule(
                    priority=rule_priority, conditions={}, is_default=True,
                ))
            else:
                if isinstance(rule_body, dict):
                    conditions = {k: float(v) for k, v in rule_body.items()}
                    rules.append(SkillMatchRule(
                        priority=rule_priority, conditions=conditions,
                        is_default=False,
                    ))

    return Skill(
        name=name,
        description=description,
        priority=priority,
        template=body.rstrip() + "\n" if not body.endswith("\n") else body,
        match_rules=tuple(rules),
        rationale=rationale,
        citations=citations,
    )


def _parse_simple_yaml(text: str) -> dict:
    """Very small subset YAML parser sufficient for our skill files.

    Supports:
      key: scalar
      key: |  (literal multi-line block)
      key:    (nested dict via indentation)
        nested_key: value
      key:    (list)
        - item
        - item
    """
    result: dict = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        # top-level: key: value or key:
        m = re.match(r"^(\w[\w_]*)\s*:\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key, val = m.group(1), m.group(2)
        if val == "|":
            # literal block scalar
            i += 1
            block: List[str] = []
            while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                block.append(lines[i][2:] if lines[i].startswith("  ") else lines[i])
                i += 1
            result[key] = "\n".join(block).rstrip()
            continue
        if val == "":
            # block: nested dict OR list
            i += 1
            sub_lines: List[str] = []
            while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                sub_lines.append(lines[i])
                i += 1
            sub_text = "\n".join(sub_lines)
            # peek first non-blank for list-vs-dict
            for sl in sub_lines:
                stripped = sl.strip()
                if not stripped:
                    continue
                if stripped.startswith("- "):
                    result[key] = [
                        s.strip()[2:].strip() for s in sub_lines
                        if s.strip().startswith("- ")
                    ]
                    break
                else:
                    # nested dict; recurse with dedented text
                    dedented = "\n".join(s[2:] if s.startswith("  ") else s for s in sub_lines)
                    result[key] = _parse_simple_yaml(dedented)
                    break
            continue
        # plain scalar
        v = val.strip()
        # try numeric
        try:
            if "." in v:
                result[key] = float(v)
            else:
                result[key] = int(v)
            i += 1
            continue
        except ValueError:
            pass
        if v.lower() == "true":
            result[key] = True
        elif v.lower() == "false":
            result[key] = False
        else:
            result[key] = v.strip('"').strip("'")
        i += 1
    return result


class SkillRegistry:
    """Registry of skills loaded from a directory of .md files.

    Routing semantics: priority-asc -> match Beliefs against each
    skill's match_rules in their priority-asc order.  First skill whose
    first matching rule fires (priority-respecting both at skill and
    rule level) wins.  Default-rule skill MUST exist and is the
    catch-all (typically priority=99 at the rule level inside one of
    the skills).

    Parameters
    ----------
    skills:
        A pre-loaded sequence of Skill instances.

    Construction helpers
    --------------------
    - ``SkillRegistry.from_directory(path)``: load all *.md files.
    """

    __slots__ = ("_skills",)

    def __init__(self, skills: Sequence[Skill]) -> None:
        if not skills:
            raise ValueError("SkillRegistry requires non-empty skills")
        names = set()
        for s in skills:
            if not isinstance(s, Skill):
                raise TypeError(f"all entries must be Skill, got {type(s).__name__}")
            if s.name in names:
                raise ValueError(f"duplicate skill name: {s.name}")
            names.add(s.name)
        self._skills = tuple(sorted(skills, key=lambda s: s.priority))

    @classmethod
    def from_directory(cls, directory: Path) -> "SkillRegistry":
        directory = Path(directory)
        if not directory.is_dir():
            raise FileNotFoundError(f"skills directory not found: {directory}")
        skills: List[Skill] = []
        for path in sorted(directory.glob("*.md")):
            skills.append(parse_skill_markdown(path.read_text(encoding="utf-8")))
        return cls(skills)

    @property
    def skills(self) -> Tuple[Skill, ...]:
        return self._skills

    def by_name(self, name: str) -> Skill:
        for s in self._skills:
            if s.name == name:
                return s
        raise KeyError(f"unknown skill: {name}")

    def select(self, belief: Beliefs) -> Tuple[Skill, SkillMatchRule]:
        """Pick the first (skill, rule) pair that matches the belief.

        Iterates all (skill, rule) pairs sorted by (skill.priority,
        rule.priority) ascending.  This means a high-priority skill's
        low-priority default rule is tried BEFORE a low-priority
        skill's high-priority rule.  Tune via the priority field in
        skill frontmatter.
        """
        # Build flat list of (skill_priority, rule_priority, skill, rule).
        candidates: List[Tuple[int, int, Skill, SkillMatchRule]] = []
        for s in self._skills:
            for r in s.match_rules:
                candidates.append((s.priority, r.priority, s, r))
        candidates.sort(key=lambda t: (t[0], t[1]))
        for _, _, s, r in candidates:
            if r.matches(belief):
                return s, r
        # Fall back to default-marked rule on any skill.
        for s in self._skills:
            for r in s.match_rules:
                if r.is_default:
                    return s, r
        raise RuntimeError("no skill matched and no default rule defined")
