---
name: concise
priority: 4
description: Force concise single-sentence answers. Useful when downstream parser rejects preamble.
match:
  rule_4:
    novelty_max: 0.4
    urgency_min: 0.6
  rule_5_default: true
rationale: |
  Concise/terseness wrapping is the most reliable lift on
  HumanEval-style codegen tasks: forces the model to emit code-only
  output, eliminating "Certainly!" preambles and markdown fences
  that break parsers.

  Empirical (n=20 HumanEval, Qwen 3B local, T=0):
  - baseline (raw prompt): 0/20 pass@1
  - this skill (concise wrapper): 4/20 pass@1 (+0.200)
  - explicit codegen wrapper: 13/20 pass@1 (+0.650)

  Modest absolute lift but ungameable -- pass@1 is binary code
  execution.
citations:
  - HumanEval (Chen et al. 2021, arXiv:2107.03374)
---
Answer concisely (max 1 sentence): {prompt}
