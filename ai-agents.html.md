# For AI agents

`artful` ships artifacts for coding agents alongside its code. This page lists
them, says where each lives in the repository, and points at the
machine-readable copies of this documentation.

## Skills

Skills are folders holding a `SKILL.md` (the [Agent Skills](https://agentskills.io) format): a description that tells an agent when to use it and a body with the procedure. Install one into your agent with `gh skill` (any host: `--agent claude-code`, `copilot`, `cursor`, `codex`, `gemini`), or use the copy bundled in the wheel.

### `artful`

Build, persist, and load storyboards — panels along a timeline — using the artful package on top of lacing. Use this skill whenever the user works with storyboards, panels, shots-as-panels, or timeline-pinned visual plans for a song / video / podcast clip. Triggers on “storyboard”, “storyboard panel”, “panel along a timeline”, “PanelBody”, “PanelImage”, “save storyboard”, “load storyboard”, “contact sheet”, “shot list as panels”, “render storyboard images”, and on any task that involves constructing or round-tripping a Storyboard through a lacing store. For Markdown round-trip with LLMs, see the `artful-markdown` skill; for the ordered, model-constraint-aware shot list that precedes the panels, see the `artful-shot-schedule` skill.

Source: [`.claude/skills/artful`](https://github.com/reeleehq/artful/tree/HEAD/.claude/skills/artful).

### `artful-markdown`

Round-trip storyboards through Markdown — artful’s canonical “give an LLM a storyboard to read or write” format. Use this skill whenever an LLM needs to author, edit, or review storyboard panels as plain text, when the user wants to hand-edit a storyboard in a text editor, or when piping storyboard data through a chat / prompt context. Triggers on “storyboard markdown”, “edit storyboard as text”, “LLM storyboard”, “from_markdown”, “to_markdown”, “panel as markdown”, “round-trip storyboard”, and on tasks that involve serializing or parsing storyboards as readable text. For building, persisting, and loading storyboards in code, see the `artful` skill.

Source: [`.claude/skills/artful-markdown`](https://github.com/reeleehq/artful/tree/HEAD/.claude/skills/artful-markdown).

### `artful-shot-schedule`

Build, persist, and reason about a shot schedule — an ordered, model-constraint-aware shot list — with artful’s `shot-schedule/v1` body schema. Use this skill whenever the user plans shots against a video model’s real limits: clip-length caps, how many characters may share a frame, aspect / resolution choices, take budgets, or batching shots into clumps. Triggers on “shot schedule”, “shot list”, “shot-list builder”, “how long can this clip be”, “clip cap”, “too many characters in the shot”, “single character per shot”, “take budget”, “clump”, “risk flags”, “ShotScheduleBody”, “ShotEntry”, “RiskFlag”, “advise the shots”, and on any task that plans shots *before* panels exist. For the panels themselves see the `artful` skill; for Markdown authoring see `artful-markdown`.

Source: [`.claude/skills/artful-shot-schedule`](https://github.com/reeleehq/artful/tree/HEAD/.claude/skills/artful-shot-schedule).

## Instruction files

Files agents read before working in this repository.

- [`CLAUDE.md`](https://github.com/reeleehq/artful/tree/HEAD/CLAUDE.md): read by Claude Code

## Machine-readable documentation

This site publishes the same documentation in forms that fit an agent’s context window:

- [`llms.txt`](https://reeleehq.github.io/artful/llms.txt): an index of every page with a one-line description ([llms.txt](https://llmstxt.org) format)
- [`artful.md`](https://reeleehq.github.io/artful/artful.md): the whole documentation as one Markdown file
- `<page>.html.md`: a rendered Markdown twin of every page, advertised from each page’s `<head>` with `<link rel="alternate" type="text/markdown">`
- [`objects.inv`](https://reeleehq.github.io/artful/objects.inv): the Sphinx inventory: a symbol-to-URL index (`sphobjinv convert plain objects.inv -`)
