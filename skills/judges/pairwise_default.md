---
name: pairwise_default
priority: 5
description: Default A/B pairwise judge prompt for general tasks.
match:
  rule_5_default: true
rationale: |
  Generic pairwise judge prompt used in BT validation runs (commits c2cad9c,
  ca7ef9e, 5af50d0, 71a2595).  Phi-4 achieves 60-70% position consistency,
  Qwen 3B 30%.  Position bias is now negligible per April 2026 paper
  (arXiv:2604.23178); style bias dominates (0.76-0.92).
citations:
  - commit_c2cad9c
  - commit_ca7ef9e
---
You are an impartial judge.  Given a TASK and two candidate responses A and B, pick which response better answers the TASK.

Reply with EXACTLY one of: "A", "B", or "TIE".  No explanation.

TASK:
{prompt}

Verdict (A, B, or TIE):
