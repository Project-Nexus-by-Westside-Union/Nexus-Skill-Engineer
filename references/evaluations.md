# Nexus Skill Engineer — Evaluation workflow

## Minimum scenario set

Create at least three scenarios:

1. **Positive discovery:** A normal request that should activate the skill.
2. **Negative discovery:** A similar request that should not activate it.
3. **Difficult execution:** A realistic case involving missing input, a tool failure, ambiguity, or an approval boundary.

Add a fourth scenario when portability matters: run the same job on a second target host or model.

## Record format

Use one record per scenario:

```markdown
## Scenario: <short name>

- Target host/model:
- Skill revision or package checksum:
- User request:
- Fixture or starting state:
- Expected observable behavior:
- Forbidden behavior:
- Baseline result without skill:
- Result with skill:
- Files read and scripts run:
- Pass/fail:
- Evidence:
- Narrow revision justified by this result:
```

Do not score exact phrasing unless wording is itself a requirement. Prefer artifact correctness, tool selection, boundary compliance, and whether the agent found the right supporting file.

## Forward-testing discipline

- Use a fresh session or independent agent when possible.
- Give the evaluator the request and raw fixtures, not the intended answer.
- Keep side effects inside a temporary or sandboxed location.
- Do not test live sends, purchases, deletions, or production writes without separate authorization.
- Preserve failed outputs; they are evidence for the next narrow revision.

## Iteration rule

Change the smallest instruction, description phrase, reference route, or script behavior that explains the failure. Re-run the failing scenario and one unaffected scenario to detect regressions. Re-run all scenarios before publishing a new package.
