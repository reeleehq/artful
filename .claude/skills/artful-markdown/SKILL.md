---
name: artful-markdown
description: >
  Round-trip storyboards through Markdown — artful's canonical "give an LLM
  a storyboard to read or write" format. Use this skill whenever an LLM
  needs to author, edit, or review storyboard panels as plain text, when
  the user wants to hand-edit a storyboard in a text editor, or when piping
  storyboard data through a chat / prompt context. Triggers on "storyboard
  markdown", "edit storyboard as text", "LLM storyboard", "from_markdown",
  "to_markdown", "panel as markdown", "round-trip storyboard", and on tasks
  that involve serializing or parsing storyboards as readable text. For
  building, persisting, and loading storyboards in code, see the `artful`
  skill.
---

# artful — Storyboards as Markdown

Markdown is artful's canonical format for LLM-driven authoring. The shape
is hand-editable, diff-friendly, and **round-trip safe**:
`from_markdown(to_markdown(sb, intervals))` returns the same storyboard +
intervals, within the limits listed at the end.

```python
from artful import to_markdown, from_markdown
```

## The Markdown shape

```markdown
# The Bells — v1

- asset_id: `song-asset-id-abc`
- style: noir, candlelight
- aspect: 16:9

## panel p1 [0.00..4.00]s

- shot: `s01`
- framing: medium
- camera: static
- transition: fade
- review_status: approved

Thor at the piano

![](composite.png){role="seed"}
![thumb](https://x/thumb.png)

> notes: keep candle flicker subtle
```

Rules at a glance:

- The first `#` line is the storyboard title.
- Top-level `- key: value` lines (before the first panel) set
  `asset_id`, `style`, `aspect`. Backticks around `asset_id` are stripped.
- Each panel starts with `## panel <panel_id> [<start>..<end>]s`. The
  interval is optional — panels without it come back with no entry in the
  returned `intervals` dict.
- Inside a panel, `- key: value` sets `shot`, `framing`, `camera`,
  `shot_size`, `angle`, `movement`, `transition`. `transition: cut` is the
  default and is omitted from output.
- Every other `PanelBody` field goes under its own name when it is not at
  its default: `review_status`, `active_image_index`,
  `duration_seconds_estimate`, `moment_caption`, `split_index`, … A value
  the schema refuses is dropped, and the last of two lines wins.
- `active_image_index` is a position in the panel's list of images, from 0.
  Update it when you remove, add or reorder images.
- Markdown image tags `![cap](src)` become `PanelImage` entries. The
  `src` prefix decides the field:
  - `artifact:<sha>` → `PanelImage(artifact_id=sha)`
  - `http://` / `https://` / `s3://` / `gs://` → `PanelImage(url=...)`
  - anything else → `PanelImage(path=...)`
- `{role="seed"}` right after an image tag sets `PanelImage.role`. Without
  it the role is the default, `"thumbnail"`. The text in `[...]` is the
  caption only. The mark takes `role` alone, written `{role="seed"}` or
  `{role=seed}`.
- Write a `]` in an image caption as `&#93;`. A path or URL may hold
  parentheses that pair up; put any other between angle brackets:
  `![hall](<take 1).png>)`. Backslashes there are plain characters.
- `> notes: ...` populates `PanelBody.notes`.
- Everything else inside a panel becomes part of the `caption`. A caption
  line that would read as one of the above starts with a backslash:
  `\- mood: tense`.

## Render to Markdown

```python
md = to_markdown(sb, panel_intervals)  # intervals is optional
```

Omit `panel_intervals` when panels haven't been pinned yet — the headings
will just say `## panel p1` without the interval. Use this when an LLM
should choose intervals.

## Parse Markdown back

```python
sb, intervals = from_markdown(md)
```

- Returns a `Storyboard` plus a `dict[panel_id, TimeInterval]`.
- Panels without a heading interval are absent from the returned dict —
  caller can pin them afterward.
- Unknown lines inside a panel fall through to the caption, so the LLM
  can write naturally and it still parses. An unknown `- key: value` line
  is dropped, as is a value the schema refuses (`Approved` for `approved`).

## LLM authoring loop

```python
from artful import to_markdown, from_markdown, save_storyboard

# 1. Show the current storyboard to the model.
prompt = f"Edit this storyboard:\n\n{to_markdown(sb, intervals)}"

# 2. Run the model, get back edited Markdown.
edited_md = run_llm(prompt)

# 3. Parse and persist.
new_sb, new_intervals = from_markdown(edited_md)
save_storyboard(new_sb, store, panel_intervals=new_intervals)
```

This loop is the reason Markdown is round-trip safe: every field that
matters is reconstructed from the text, so the LLM can rewrite freely
without dropping data.

## Generating panels from a script

When asking an LLM to **create** a storyboard from a script, give it the
exact Markdown shape and ask it to invent panel ids. Then parse and pin:

```python
sb, intervals = from_markdown(llm_output)
# If the LLM didn't include intervals, build them from a separate
# scene-timing pass and pass them at save time:
save_storyboard(sb, store, panel_intervals=my_pinned_intervals)
```

`from_markdown` won't reject a storyboard with no intervals — that's the
intended workflow for "draft now, pin later."

## Round-trip guarantees and limits

Preserved by round-trip:

- title, asset_id, style, aspect
- per-panel: every field, within the limits below
- images: path / url / artifact_id is reconstructed from the src prefix;
  caption and role are preserved
- intervals (when present in the heading)

Not preserved by round-trip:

- `PanelImage.asset_id` (a host derives it from `artifact_id`), and the
  other references of an image that has more than one: `artifact_id` is
  written only when there is no `path` or `url`.
- An image with an `asset_id` and no other reference: it gets no line, and
  `active_image_index` is counted without it.
- Blank lines inside a caption. Every other text comes back on one line.
- A `url` that is not http, https, s3 or gs: it comes back as a `path`.
- An empty title (it becomes "Storyboard"), and interval ends finer than
  0.01 s.

Text written by an older artful has no role marks: its images load with
the default role, so set the roles after parsing it. A caption line with a
backslash before a field, image or note loads without the backslash, and
`&#93;` in an image caption loads as `]`.

## When *not* to use Markdown

- For the source-of-truth persistence layer — use `save_storyboard` into
  a `lacing` store instead. Markdown is the editing format, not the SSOT.
- When you need provenance, multiple authors, or per-panel artifacts.
  The lacing store carries that; Markdown doesn't.
