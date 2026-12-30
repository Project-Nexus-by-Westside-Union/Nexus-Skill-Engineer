---
name: nexus-skill-engineer
description: Creates, audits, adapts, and packages Nexus Research-branded portable Agent Skills for OpenClaw, Hermes Agent, Codex, ChatGPT workspace agents, Claude Code, Grok Build, and Grok Bot. Use when turning a repeated workflow or documentation into a SKILL.md, checking cross-agent compatibility, improving skill discovery and progressive disclosure, building evaluations, or preparing a skill bundle for another platform.
license: MIT
metadata:
  author: Westside Union / Nexus Research
  version: "1.2.0"
---

# Nexus Skill Engineer

Nexus Skill Engineer builds one trustworthy portable skill before considering platform-specific plugins. Plugins are distribution and integration containers; the reusable workflow belongs in a standards-compliant skill. Keep **Nexus Research** visible in user-facing metadata and branding (using **Nexus** in short skill or package slugs where brevity helps) while preserving neutral compatibility with every supported agent platform.

## Select the job

- **Create:** Turn a stable, repeated workflow into a new skill.
- **Audit:** Diagnose an existing skill without changing it unless asked.
- **Adapt:** Preserve the canonical workflow while adding the smallest host-specific adapter.
- **Package:** Produce a versioned ZIP for installation or import without overwriting prior bundles.
- **Evaluate:** Test discovery, execution, safety boundaries, and output quality with realistic scenarios.

For target paths, invocation syntax, and host-specific extensions, read [references/platforms.md](references/platforms.md). For detailed quality criteria, read [references/quality-standard.md](references/quality-standard.md). For evaluation design, read [references/evaluations.md](references/evaluations.md).

## Core contract

1. Use the open Agent Skills directory shape as the canonical source:

   ```text
   skill-name/
   ├── SKILL.md
   ├── scripts/       # only deterministic helpers that earn their maintenance cost
   ├── references/    # detail loaded only when needed
   ├── assets/        # files copied into outputs, not instructions
   └── agents/        # optional host UI metadata
   ```

2. Keep canonical frontmatter portable: `name`, `description`, and only the shared optional fields `license`, `compatibility`, `metadata`, and `allowed-tools`. Put host-only configuration in host adapter files when possible.
3. Treat a skill as instructions, not authority. It cannot grant tools, credentials, network access, filesystem access, or permission for external actions.
4. Preserve user intent, originals, and authorization boundaries. Do not silently broaden a workflow or replace the user's chosen product.
5. Prefer one canonical source with adapters or symlinks over divergent copies.

## Create or adapt

1. **Define the observable job.** Write one sentence describing the outcome, the trigger, and the boundary. If it covers unrelated jobs, split it.
2. **Collect evidence.** Use real failures, repeated prompts, or maintained source material. Do not encode guesses as universal rules.
3. **Design discovery first.** Choose a lowercase hyphenated name. Write a third-person description that front-loads what the skill does and includes concrete trigger language such as “Use when…”.
4. **Choose instruction freedom.**
   - Use outcome-oriented guidance for contextual work.
   - Use a preferred sequence for workflows with meaningful ordering.
   - Use scripts and validators for fragile, repetitive, or machine-verifiable operations.
5. **Write the smallest useful entrypoint.** Keep `SKILL.md` focused and below 500 lines. Move conditional detail into one-level references and explain exactly when each reference should be read.
6. **Make execution explicit.** Distinguish “run this script” from “read this file.” List dependencies and fail with actionable messages.
7. **Add verification.** For risky or batch work, prefer `plan → validate → execute → verify`. Keep write actions behind the authorization required by the host and user.
8. **Add only justified adapters.** Use [references/platforms.md](references/platforms.md) to map discovery paths and optional metadata without contaminating the portable core.

## Audit

The bundled utilities require Python 3.9 or newer and use only the standard library.

Run the deterministic audit first:

```bash
python3 scripts/audit_skill.py /path/to/skill --strict-portable
```

Use `--format json` when another tool will consume the findings. Then inspect the semantic questions the script cannot prove:

- Does the description route relevant requests without attracting unrelated work?
- Does every instruction change decisions or prevent an observed failure?
- Are platform names, tool names, paths, and prerequisites accurate?
- Are external mutations gated at the moment of action?
- Do examples clarify behavior rather than overfit wording?
- Can a fresh agent find the right reference without reading every file?

Report findings as **error**, **warning**, or **advice**. Separate shared-standard problems from host-specific limitations. Do not claim compatibility solely because syntax validates.

## Package

Audit before packaging. Then run:

```bash
python3 scripts/package_skill.py /path/to/skill --output-dir /path/to/dist
```

The packager creates a content-addressed ZIP and checksum. It excludes caches, version-control internals, and prior distribution folders. It never replaces a different prior bundle unless the caller explicitly requests `--force` for the identical output path.

For local installation, prefer a symlink or the host's native installer so one source remains authoritative. Do not install into every host automatically; installation locations can carry different trust, precedence, and sharing semantics.

## Evaluate and iterate

Before expanding instructions, create at least three realistic scenarios:

1. an obvious positive trigger;
2. a near-miss that should not trigger;
3. a difficult execution case with a failure or approval boundary.

Compare behavior without the skill and with the skill. Use a fresh session or agent for the skill-enabled run so prior conversation does not mask discovery problems. Observe which files it reads, which steps it skips, and whether it stops at the intended boundary. Read [references/evaluations.md](references/evaluations.md) for the evaluation record format.

Make the narrowest correction supported by the evidence. Re-run the audit and affected scenarios after each material change.

## Completion standard

A portable skill is ready only when:

- its name, description, and directory validate;
- its body is concise and references are discoverable;
- deterministic helpers run successfully on representative fixtures;
- at least three realistic evaluations have recorded outcomes;
- target-platform claims are verified against current official documentation;
- packaging preserves earlier versions and includes a checksum;
- the handoff distinguishes native support, adapter support, and unverified support.
