"""skills.lab — Markdown-based skill catalogue with belief-vector routing.

Inspired by google/skills + Warp's "agentic substrate" pattern: rather
than hardcoding encoder template strings as Python module constants,
store them as discoverable Markdown files with YAML-style frontmatter.

Use case: any LLM workflow that needs:
- Hot-reloadable templates without code edits
- Belief/feature-based routing (BV cosine, threshold rules)
- Audit-trail metadata (rationale + citations) per skill
- Composable + filterable skill catalogues

MIT-licensed.
"""

from skills_lab.registry import (
    Skill,
    SkillMatchRule,
    SkillRegistry,
    parse_skill_markdown,
)

__version__ = "0.1.0"
__all__ = [
    "Skill",
    "SkillMatchRule",
    "SkillRegistry",
    "parse_skill_markdown",
]
