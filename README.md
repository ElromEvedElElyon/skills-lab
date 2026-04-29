# skills.lab

> Hot-reloadable Markdown skills for LLM workflows. Inspired by [google/skills](https://github.com/google/skills) + [Warp](https://github.com/warpdotdev/warp)'s "agentic substrate" pattern.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## What this is

Most LLM workflows hardcode their prompt templates as Python module constants. That's fine for tiny projects, but as your encoder/judge/retrieval logic grows, you need:

- **Hot-reload** without code edits
- **Audit trail** (rationale + commit citations) per template
- **Belief / feature-based routing** (cosine, threshold rules)
- **Composable + filterable** catalogues
- **External skill packs** (`pip install skills-lab-foo`)

`skills.lab` provides this with a single Markdown convention:

```markdown
---
name: codegen_strict
priority: 1
description: Strict codegen wrapper. Output ONLY Python code.
match:
  rule_1:
    novelty_min: 0.5
rationale: |
  +65% pass@1 on HumanEval execution-based eval (Qwen 3B local n=20).
  Mechanism: matches parser requirements, eliminates preamble-rejection.
citations:
  - HumanEval Chen 2021
---
Complete the following Python function. Output ONLY Python code, no markdown fences:

{prompt}
```

## Install

```bash
pip install skills-lab
```

## Quick start

```python
from skills_lab import SkillRegistry

# Load all .md skills from a directory
reg = SkillRegistry.from_directory("./skills/encoders")

# Match against a feature/belief object (any dict or attribute-bearing object)
beliefs = {"novelty": 0.7, "urgency": 0.5}
skill, rule = reg.select(beliefs)

# Render the template
prompt = skill.render("Write a function to merge two sorted lists")
print(prompt)
# -> "Complete the following Python function. Output ONLY Python code, no markdown fences:\n\nWrite a function to merge two sorted lists"
```

## CLI

```bash
# Browse the catalogue
python -m skills_lab.cli list

# Show one skill in detail (frontmatter + rationale + body)
python -m skills_lab.cli info encoders codegen_strict

# Validate all skills parse correctly (CI gate)
python -m skills_lab.cli validate

# ASCII tree of skills/
python -m skills_lab.cli tree

# Render a skill against a sample prompt
python -m skills_lab.cli run encoders codegen_strict --prompt "..."
```

## Bundled skills (illustrative)

This repo ships a tiny demo catalogue showing the empirical record from the [judge.lab](https://github.com/ElromEvedElElyon/judge-lab) HumanEval execution-based eval:

- **`encoders/concise.md`** — terseness wrapper (+0.200 pass@1, real but modest)
- **`encoders/codegen_strict.md`** — codegen-tuned wrapper (**+0.650 pass@1, MASSIVE**)
- **`judges/pairwise_default.md`** — generic A/B BT judge prompt
- **`judges/pairwise_codegen_strict.md`** — codegen-specific BT judge prompt

You'd add your own `encoders/`, `judges/`, `retrieval/` etc. directories.

## Frontmatter schema

| Key | Type | Required | Notes |
|---|---|---|---|
| `name` | str | yes | unique within pack |
| `priority` | int | yes | lower = tried first across packs |
| `description` | str | yes | one-liner |
| `match` | dict | yes | `rule_K: {field_min: x, field_max: y}` or `rule_K_default: true` |
| `rationale` | block scalar | optional | multi-line explanation |
| `citations` | list | optional | `[arXiv id, commit SHA, paper title]` |

Routing semantics: skills are sorted by `skill.priority` ASC. Within each skill, rules are sorted by `rule.priority` ASC (e.g. `rule_1` before `rule_2`). First `(skill, rule)` pair where `rule.matches(beliefs)` returns True wins.

## Why Markdown?

Because templates ARE prose with metadata. Embedding them in Python as triple-quoted strings is fine until you have 50 of them and need to:
- Read the rationale at a glance
- Audit which template won which experiment
- Hot-reload without restarting the daemon
- Ship per-domain skill packs separately

`skills.lab` makes the catalogue first-class.

## Companion: judge.lab

Skills decide HOW to format the prompt. [`judge.lab`](https://github.com/ElromEvedElElyon/judge-lab) decides whether the OUTPUT is any good — Bradley-Terry pairwise audits, conformal abstention, execution-based eval. They compose:

```python
from skills_lab import SkillRegistry
from judge_lab import PairwiseJudge, run_humaneval_case

reg = SkillRegistry.from_directory("./skills/encoders")
skill, _ = reg.select(beliefs)
prompt = skill.render(case["prompt"])
out = my_llm(prompt)
result = run_humaneval_case(case, out)  # ungameable pass@1
```

## License

MIT. Use freely.
