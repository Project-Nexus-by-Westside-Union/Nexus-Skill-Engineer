# Nexus Skill Engineer

**Create once. Validate carefully. Use across agent platforms.**

Nexus Skill Engineer is a portable toolkit for creating, auditing, adapting,
evaluating, and packaging reusable Agent Skills.

It follows the open Agent Skills format and keeps one canonical `SKILL.md` as
the source of truth. Platform-specific behavior is handled through lightweight
adapters instead of maintaining conflicting copies of the same workflow.

Developed by **Westside Union / Nexus Research**.

## What it does

Nexus Skill Engineer helps an agent or developer:

- turn a repeated workflow into a focused Agent Skill;
- improve skill descriptions and activation accuracy;
- apply progressive disclosure without unnecessary context use;
- audit naming, structure, references, scripts, and portability;
- design realistic evaluations and validation loops;
- adapt a canonical skill for different agent platforms;
- create content-addressed ZIP packages without overwriting earlier versions.

## Supported platforms

Native Agent Skills compatibility:

- OpenClaw
- Hermes Agent
- OpenAI Codex
- Claude Code
- Grok Build

Managed adaptation support:

- ChatGPT workspace agents / Dots
- Grok Bot

OpenClaw has been tested directly. The remaining platforms are aligned with
their current official documentation and should receive a native smoke test
before marketplace publication or production deployment.

## Package structure

```text
nexus-skill-engineer/
├── LICENSE
├── README.md
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   ├── platforms.md
│   ├── quality-standard.md
│   └── evaluations.md
├── scripts/
│   ├── audit_skill.py
│   └── package_skill.py
└── tests/
    └── test_skill_tools.py
```

## Quick start

1. Extract the ZIP package.
2. Place or link the `nexus-skill-engineer` folder in the platform's supported
   skills directory.
3. Start a new agent session if the platform does not refresh skills
   automatically.
4. Ask the agent to use **Nexus Skill Engineer** to create or audit a skill.

Common installation locations:

- OpenClaw workspace: `<workspace>/skills/nexus-skill-engineer`
- Shared Agent Skills location: `~/.agents/skills/nexus-skill-engineer`
- Hermes Agent: `~/.hermes/skills/nexus-skill-engineer`
- Claude Code: `~/.claude/skills/nexus-skill-engineer`
- Grok Build: `~/.grok/skills/nexus-skill-engineer`

Consult `references/platforms.md` before installation because discovery,
precedence, sharing, and plugin behavior differ by host.

## Audit a skill

Python 3.9 or newer is required. The bundled utilities use only the Python
standard library.

```bash
python3 scripts/audit_skill.py /path/to/skill --strict-portable
```

For machine-readable output:

```bash
python3 scripts/audit_skill.py /path/to/skill \
  --strict-portable \
  --format json
```

The audit checks core frontmatter (including multi-line YAML values and
duplicate keys), naming, directory alignment, reference integrity and symlink
boundaries, unlinked references, entry-point length, path portability,
secret-hygiene checks, and selected progressive-disclosure risks.

Use `--allow-dir-mismatch` when auditing directly inside a differently named
repository checkout, and `--fail-on-warning` in CI to require zero warnings.

A passing structural audit does not prove that a skill makes good decisions.
Behavioral evaluation is still required.

## Package a skill

```bash
python3 scripts/package_skill.py /path/to/skill \
  --output-dir /path/to/dist
```

The packager:

- creates a cross-platform deterministic ZIP using the canonical `name` from `SKILL.md`;
- assigns a content-derived filename;
- produces a SHA-256 checksum file;
- excludes caches, `.env` secret files, prior distribution folders, and the output directory;
- refuses symlinks that resolve outside the skill root;
- writes atomically and preserves earlier versions instead of silently replacing them.

## Run tests

```bash
python3 -m unittest discover -s tests -v
```

## Evaluation standard

Before publishing a skill, test at least:

1. an obvious request that should activate it;
2. a similar request that should not activate it;
3. a difficult case involving missing input, failure recovery, or an approval
   boundary.

Use a fresh session where possible. Evaluate observable behavior and resulting
artifacts, not exact wording.

See `references/evaluations.md` for the evaluation record format.

## Design principles

- One canonical skill with minimal platform adapters.
- Concise `SKILL.md`; details load only when needed.
- Scripts for deterministic or fragile operations.
- Clear validation and recovery steps.
- No credentials inside skill content.
- A skill never grants tools, access, or authorization.
- External messages, purchases, deletions, publication, and production changes
  remain subject to the host's and user's approval rules.
- Native, managed-import, and prompt-only compatibility are described honestly.

## Verification status

Version: **1.2.0**

Current checks:

- Codex skill validation: passed
- Nexus Research portability audit: passed with no warnings
- OpenClaw discovery: ready, eligible, visible, and user-invocable
- Content-addressed packaging: passed
- Package checksum verification: passed
- Google Drive download verification: exact byte match
- SkillSpector static scan: SAFE / LOW risk

## License

MIT License

## Maintainer

**Westside Union / Nexus Research**
