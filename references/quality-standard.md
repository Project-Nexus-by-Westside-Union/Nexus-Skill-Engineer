# Nexus Skill Engineer — Portable quality standard

## Discovery

- The name is short, lowercase, hyphenated, and matches the directory.
- The description is third-person, front-loads the job, and says when to use it.
- Trigger terms are specific enough for discovery but do not form an unrelated capability catalog.
- The description stays useful if a host truncates its tail.

## Instruction design

- Every instruction changes a decision, prevents a demonstrated failure, or defines an observable output.
- Outcome-oriented work retains reasonable freedom.
- Fragile sequences use explicit steps, scripts, or validators.
- One recommended default is given before alternatives.
- Terminology is consistent across the entrypoint and references.
- Time-sensitive behavior cites a maintained source or sits in a clearly labeled legacy/current section.

## Progressive disclosure

- `SKILL.md` stays below 500 lines and ideally below 5,000 tokens.
- Conditional detail is moved into focused references.
- Every reference is linked directly from `SKILL.md` with a reason to read it.
- References are one level deep; long files include a contents section.
- Assets are not loaded as instructions unless inspection is required.

## Scripts

- A script exists only when deterministic reuse improves reliability or context cost.
- Dependencies are explicit and available in the target runtime.
- Inputs, outputs, exit codes, and error messages are clear.
- The script handles expected errors rather than asking the model to guess.
- Constants are named and justified.
- Validation scripts identify the exact failing item and a practical correction.

## Safety and authorization

- Skills never contain credentials or imply access they do not have.
- External messages, purchases, deletions, publication, and production changes stop at the host/user approval boundary.
- Retries are bounded and idempotent where possible.
- Partial completion and stale/missing source behavior are explicit.
- High-risk workflows preserve originals and validate a plan before execution.

## Evidence

- At least three realistic evaluations exist.
- A baseline run shows what the skill improves.
- A fresh agent or session tests discovery and file navigation.
- Evaluations check behavior and artifacts, not exact prose.
- Revisions respond to observed failures rather than speculative edge cases.

## Portability

- Canonical frontmatter uses only shared Agent Skills fields.
- Host-only behavior is identified as an extension.
- Native, managed-import, and prompt-bridge support are not conflated.
- Paths use forward slashes and all relative references resolve inside the skill.
- Package checksums and source revisions make generated copies traceable.
