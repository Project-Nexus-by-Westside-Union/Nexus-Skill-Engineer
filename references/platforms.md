# Nexus Skill Engineer — Platform compatibility

Use the open [Agent Skills specification](https://agentskills.io/specification) as the portable core. Platform behavior changes; verify official documentation before publishing a compatibility claim.

## Compatibility levels

- **Native:** The host discovers a `SKILL.md` directory and progressively loads it.
- **Native with extensions:** The portable core works, while the host accepts additional fields or adapter files.
- **Managed import:** The host can import or create a skill through its UI, library, or plugin system, but local filesystem placement is not the primary interface.
- **Prompt bridge:** The workflow can be pasted or attached, but native discovery is unverified. Do not label this native support.

## OpenClaw

- Level: **Native with extensions**.
- Workspace source: `<workspace>/skills/<name>/SKILL.md`.
- Shared portable source: `<workspace>/.agents/skills/<name>/SKILL.md` or `~/.agents/skills/<name>/SKILL.md` where the active state permits it.
- Plugins can ship skill directories declared by `openclaw.plugin.json`.
- OpenClaw eligibility, allowlists, tools, credentials, and sandboxing remain separate from skill discovery.
- Managed library imports preserve immutable revisions; do not edit managed revision storage directly.

Prefer the workspace `skills/` directory for an OpenClaw-owned skill and `.agents/skills/` when one repository must serve several compatible agents.

Official reference: <https://docs.openclaw.ai/tools/skills>

## Hermes Agent

- Level: **Native with extensions**.
- Personal source: `~/.hermes/skills/<category>/<name>/SKILL.md`.
- Hermes supports the Agent Skills standard, progressive disclosure, support files, slash commands, and plugin-bundled namespaced skills.
- Hermes-specific metadata belongs under `metadata.hermes` only when required. Keep credentials outside the skill.
- Installed changes normally apply to new sessions unless the host explicitly refreshes its cache.

Official references:

- <https://hermes-agent.nousresearch.com/docs/user-guide/features/skills>
- <https://github.com/NousResearch/hermes-agent/blob/main/website/docs/guides/work-with-skills.md>

## Codex and ChatGPT skills

- Level: **Native with extensions**.
- Repository source: `.agents/skills/<name>/SKILL.md`.
- Personal source: `~/.agents/skills/<name>/SKILL.md`.
- Optional `agents/openai.yaml` supplies UI metadata, invocation policy, and MCP dependencies.
- Use a plugin when distributing multiple skills, connectors, or presentation assets through OpenAI's plugin directory. Keep the workflow itself in the skill.
- ChatGPT workspace agents—sometimes informally called Dots—can use skills through the managed agent builder and plugin system. Filesystem paths alone do not publish a skill to the managed workspace.

Official references:

- <https://learn.chatgpt.com/docs/build-skills>
- <https://openai.com/index/introducing-workspace-agents-in-chatgpt/>

## Claude Code

- Level: **Native with extensions**.
- Project source: `.claude/skills/<name>/SKILL.md`.
- Personal source: `~/.claude/skills/<name>/SKILL.md`.
- Plugin source: `<plugin>/skills/<name>/SKILL.md`.
- Claude Code follows the Agent Skills standard and adds invocation control, subagent execution, dynamic context injection, and other host fields.
- Do not put Claude-only frontmatter in the canonical skill if other hosts must parse it. Add a Claude adapter or document the optional extension.
- Avoid reserved host names such as `synced` and `anthropic-skills`.

Official reference: <https://code.claude.com/docs/en/skills>

## Grok Build

- Level: **Native with extensions**.
- Project source: `.grok/skills/<name>/SKILL.md`.
- Personal source: `~/.grok/skills/<name>/SKILL.md`.
- Grok also discovers `~/.agents/skills/` and reads Claude Code skill and plugin layouts.
- Grok accepts host fields such as `when-to-use`, `paths`, `user-invocable`, and `disable-model-invocation`; keep these out of the canonical core unless the package explicitly targets Grok.
- Grok plugins can bundle skills, agents, hooks, MCP servers, and LSP servers. Use a plugin only when those integrations are actually needed.

Official reference: <https://docs.x.ai/build/features/skills-plugins-marketplaces>

## Grok Bot

- Level: **Managed import**.
- Create or save a private skill through the Bot interface, a demonstrated task, or an installed marketplace package.
- A useful Bot skill states when to use it, required access, sequence, validation, output, and approval boundaries.
- Test a safe one-time task before attaching a routine or event trigger.
- Do not assume a Grok Build filesystem skill automatically appears in Grok Bot's managed private-skill library.

Official reference: <https://docs.x.ai/grok-bot/skills-routines-and-automations>

## Installation strategy

Use one of these patterns, in order of preference:

1. **Shared repository source:** Store the canonical folder under `.agents/skills/`; point compatible hosts to it or add minimal project-local symlinks.
2. **Personal canonical source:** Store under `~/.agents/skills/`; symlink host-specific personal paths when the host officially follows symlinks.
3. **Content-addressed bundle:** Import the same ZIP into managed libraries and record the checksum.
4. **Platform plugin wrapper:** Package the skill with connectors or hooks only when distribution or runtime integration requires it.

Never maintain several hand-edited copies. If a host requires transformed content, generate it from the canonical source and record the source hash.
