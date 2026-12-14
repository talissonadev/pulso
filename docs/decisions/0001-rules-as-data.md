# 1. Rules as data

Status: accepted · 2026-12-13

## Context

Points change often: a new quarter, a new campaign, a metric that stopped making sense. When the
scoring lives in code, every change waits for a developer, gets mixed with unrelated changes, and
the people who own the rules cannot read them.

## Decision

Scoring rules live in a TOML file (`src/pulso/rules/default.toml`, or any file in `PULSO_RULES`).
Each role lists its metrics, and each metric earns points either by bands of value or per unit up
to a cap. The code only knows how to compute metrics and how to apply bands.

The file is validated when it loads. Unknown roles or metrics, a rule with both or neither scoring
mode, repeated thresholds, an uncapped per-unit rule and a band that pays more for a worse result
are all rejected with a message that names the role and the metric.

## Consequences

- Changing what a metric is worth is a one-line change that anyone can review.
- Every rule is testable on its own (`MetricRule.points_for`).
- Rules are versioned (`version = 1`), so a future format can be migrated explicitly.
- A typo cannot silently zero someone's score: invalid files do not load.
