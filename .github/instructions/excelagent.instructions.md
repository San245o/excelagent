---
applyTo: "**/*.py"
description: "Use model-driven dashboard rules for this Streamlit Excel agent: first-5-row analysis, robust failure handling, and cohesive dark chart styling."
---

# Excel Agent Conventions

## Model and Reasoning
- For auto-analysis/dashboard generation, include schema and the first 5 rows in model context before chart generation.
- Prefer reasoning-first outputs: capture and display brief model thinking before execution.

## Dashboard Quality
- Produce multiple complementary charts (3 to 6 when feasible) with clear titles and readable axis labels.
- Maintain a cohesive color system across charts and tables; avoid bright white default table fills on dark dashboards.
- Prefer Plotly outputs that render well in Streamlit.

## Reliability
- Do not fail silently; persist and display errors in the UI.
- If generated code fails once, run one automatic repair pass with error feedback.
- Guard against common data issues (for example NaN values in scatter marker size).

## Deployment Safety
- Keep optional dependencies optional where practical (for example .env loading) so deployment environments do not crash at import time.
