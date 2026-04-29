---
name: codegen_strict
priority: 1
description: Strict codegen wrapper. Output ONLY Python code, no fences, no explanation. The MASSIVE win on HumanEval execution-based eval.
match:
  rule_1:
    novelty_min: 0.5
rationale: |
  Explicit codegen-tuned wrapper. Outperforms generic concise prefix
  3.25x on HumanEval execution-based eval (Qwen 3B local n=20):

  - baseline (raw prompt):           0/20 pass@1
  - concise wrapper:                 4/20 pass@1 (+0.200)
  - this skill (codegen_strict):    13/20 pass@1 (+0.650)

  Mechanism: matches the parser's exact requirements (no markdown
  fences, no docstring repeat, no preamble).  Eliminates parse-time
  rejection of otherwise-correct LLM outputs.
citations:
  - HumanEval (Chen et al. 2021, arXiv:2107.03374)
  - LiveCodeBench (Jain et al. 2024, arXiv:2403.07974)
---
Complete the following Python function. Output ONLY Python code, no markdown fences, no explanation, no docstring repeat:

{prompt}
