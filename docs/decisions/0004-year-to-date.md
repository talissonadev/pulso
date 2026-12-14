# 4. Year to date: pooled values, summed points

Status: accepted · 2026-12-13

## Context

The ranking has two views: the month, and the year until that month. There are two common ways to
get year-to-date numbers, and both are often done wrong.

Averaging monthly percentages gives a quiet month the same weight as a busy one. One happy answer
in January (CSAT 100%) and nine unhappy ones in February (CSAT 0%) average to 50%, while the real
year-to-date CSAT is 10%.

## Decision

- **Values** shown in the year-to-date view are computed from the pooled raw data of the whole
  window: all answers, all tasks, all renewals. NRR and logo churn follow the accounts active on
  1 January to the end of the window.
- **Points** in the year-to-date view are the sum of the monthly points, like a championship. Every
  month counts, and a strong December cannot erase a weak year, or the other way around.

`scoring.accumulate` builds the year-to-date score from the monthly ones and refuses to mix people
or rule sets. A test checks, on the sample data, that year-to-date points always equal the sum of
the monthly points.

## Consequences

- The values are statistically correct, and the points reward consistency.
- The maximum year-to-date score grows with the months, so the dashboard always shows points
  against the maximum possible so far.
