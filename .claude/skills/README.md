# Vendored Agent Skills

24 skills copied from upstream repositories on **2026-08-23**. These are vendored snapshots, not
submodules — nothing here updates on its own.

Claude Code discovers every `<dir>/SKILL.md` in this folder automatically. The invocable name is the
`name:` field in each file's frontmatter; every directory here is named to match it.

## Contents

| Skill | Source repo | Branch | Upstream path | Commit |
|---|---|---|---|---|
| `frontend-design` | `anthropics/skills` | main | `skills/frontend-design/` | `3b3fad9` |
| `skill-creator` | `anthropics/skills` | main | `skills/skill-creator/` | `3b3fad9` |
| `ui-ux-pro-max` | `nextlevelbuilder/ui-ux-pro-max-skill` | main | `.claude/skills/ui-ux-pro-max/` | `bc826e2` |
| `design` | `nextlevelbuilder/ui-ux-pro-max-skill` | main | `.claude/skills/design/` | `bc826e2` |
| `brand` | `nextlevelbuilder/ui-ux-pro-max-skill` | main | `.claude/skills/brand/` | `bc826e2` |
| `design-system` | `nextlevelbuilder/ui-ux-pro-max-skill` | main | `.claude/skills/design-system/` | `bc826e2` |
| `ui-styling` | `nextlevelbuilder/ui-ux-pro-max-skill` | main | `.claude/skills/ui-styling/` | `bc826e2` |
| `slides` | `nextlevelbuilder/ui-ux-pro-max-skill` | main | `.claude/skills/slides/` | `bc826e2` |
| `banner-design` | `nextlevelbuilder/ui-ux-pro-max-skill` | main | `.claude/skills/banner-design/` | `bc826e2` |
| `design-taste-frontend` | `Leonxlnx/taste-skill` | main | `skills/taste-skill/` *(renamed)* | `72e2995` |
| `vercel-react-best-practices` | `vercel-labs/agent-skills` | main | `skills/react-best-practices/` *(renamed)* | `dd089a8` |
| `vercel-react-native-skills` | `vercel-labs/agent-skills` | main | `skills/react-native-skills/` *(renamed)* | `dd089a8` |
| `gsap-core` | `greensock/gsap-skills` | main | `skills/gsap-core/` | `aed9cfd` |
| `gsap-timeline` | `greensock/gsap-skills` | main | `skills/gsap-timeline/` | `aed9cfd` |
| `gsap-scrolltrigger` | `greensock/gsap-skills` | main | `skills/gsap-scrolltrigger/` | `aed9cfd` |
| `gsap-plugins` | `greensock/gsap-skills` | main | `skills/gsap-plugins/` | `aed9cfd` |
| `gsap-react` | `greensock/gsap-skills` | main | `skills/gsap-react/` | `aed9cfd` |
| `gsap-frameworks` | `greensock/gsap-skills` | main | `skills/gsap-frameworks/` | `aed9cfd` |
| `gsap-performance` | `greensock/gsap-skills` | main | `skills/gsap-performance/` | `aed9cfd` |
| `gsap-utils` | `greensock/gsap-skills` | main | `skills/gsap-utils/` | `aed9cfd` |
| `motion-framer` | `freshtechbro/claudedesignskills` | main | `.claude/skills/motion-framer/` | `1da73fe` |
| `convex-create-component` | `get-convex/agent-skills` | main | `skills/convex-create-component/` | `6843b65` |
| `handoff` | `REMvisual/claude-handoff` | **master** | `skills/handoff/` | `c407845` |
| `handoffplan` | `REMvisual/claude-handoff` | **master** | `skills/handoffplan/` | `c407845` |

Three directories were renamed on copy so the folder matches the frontmatter `name:` —
`taste-skill` → `design-taste-frontend`, `react-best-practices` → `vercel-react-best-practices`,
`react-native-skills` → `vercel-react-native-skills`.

## Known gaps

**`banner-design` and `design` reference skills that were never published.** Both call into
`.claude/skills/ai-artist/` and `.claude/skills/ai-multimodal/` (for image generation via Gemini),
which do not exist in the `ui-ux-pro-max-skill` repo. Their image-generation paths will fail. The
non-image parts of `design` (logo/icon/CIP/slides guidance, `references/`, `scripts/logo`,
`scripts/cip`) are self-contained and work.

Both also mention the `chrome-devtools` skill, which ships with the Chrome DevTools MCP server
rather than this repo.

`brand` and `design-system` reference `assets/design-tokens.json` — that is an **output** their
`scripts/sync-brand-to-tokens.cjs` and `scripts/generate-tokens.cjs` write into *your* project, not
a file that should already exist here. `design-system/templates/design-tokens-starter.json` is the
seed.

## Name collision

`design` shadows Claude Code's built-in `design` skill (the Claude Design canvas). Project-local
skills win, so `/design` resolves to the ui-ux-pro-max one. To get the built-in back:

```sh
rm -rf .claude/skills/design
```

The other six skills in that suite are unaffected.

## Not installed

Rows 04 (`Jpisnice/shadcn-ui-mcp-server`) and 05 (`21st-dev/magic-mcp`) of the source list are MCP
servers, not skills — neither repo contains a `SKILL.md`. They install via `.mcp.json` as
npx-launched servers and both require API keys.

## Refreshing a skill

```sh
git clone --depth 1 --filter=blob:none --sparse -b <branch> https://github.com/<repo>.git /tmp/src
git -C /tmp/src sparse-checkout set <upstream/path>
rm -rf .claude/skills/<name> && cp -r /tmp/src/<upstream/path> .claude/skills/<name>
```

Then update the commit column above.

## Related

`../hooks/precompact-handoff.sh` ships with `REMvisual/claude-handoff`. It is staged but **not
wired** — no `PreCompact` entry exists in `settings.json`. Enabling it makes every future session in
this project auto-write a handoff before compaction.
