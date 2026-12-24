> built 2026-12-24 05:08 UTC from d69aaf5 (main) · artful 0.0.23. Details: build_info.json

# index.html.md

# artful

Storyboard data model and exporters — lacing-native panels along a timeline.

A *storyboard* is a sequence of *panels* along a timeline (a song, a video, a podcast clip). Each panel pins an interval of the master asset, optionally points at a project shot, and carries one or more images plus directorial annotations (caption, framing, camera, transition, notes). Panels are persisted as [lacing](https://github.com/reeleehq/lacing) annotations, so a storyboard is queryable, exportable, and round-trippable through every adapter lacing already supports (TextGrid, EAF, JAMS, OTIO, WebVTT, Web Annotation, …) without artful having to reinvent any of it.

artful is **not** the renderer. It’s the panels-along-a-timeline plan that drives a renderer: an LLM authors panels from a script, a human reviews the contact sheet, the same panel data feeds downstream image / video generation.

## Install

```bash
pip install artful
```

Requires `pydantic>=2.6` and `lacing>=0.0.13`.

## Quick start

```python
from artful import (
    PanelBody,
    PanelImage,
    Storyboard,
    panel_intervals_from_panels,
    save_storyboard,
    load_storyboard,
)
from lacing import MemoryStore

sb = Storyboard(
    title="The Bells — v1",
    asset_id="song-asset-id-abc",
    style="noir, candlelight",
    panels=(
        PanelBody(
            panel_id="p1",
            caption="Thor at the piano",
            framing="medium",
            images=(PanelImage(path="composite.png", role="seed"),),
        ),
        PanelBody(
            panel_id="p2",
            caption="Bells over winter sky",
            framing="wide",
            camera="slow push-in",
        ),
    ),
)

# Pin each panel to a time interval (seconds on the master timeline).
intervals = panel_intervals_from_panels(
    [
        ("p1", 0.0, 4.0),
        ("p2", 4.0, 8.0),
    ]
)

store = MemoryStore()
save_storyboard(sb, store, panel_intervals=intervals)

# ... later, possibly in a different process / backend ...
loaded = load_storyboard(store, asset_id="song-asset-id-abc")
```

The store can be any `lacing.IntervalAnnotationStore` (`MemoryStore`, `SQLiteStore`, `PostgresStore`, …); the persistence layer is lacing’s.

## Authoring with LLMs (Markdown)

Markdown is artful’s canonical “give an LLM a storyboard to read or write” format. It round-trips through `to_markdown` / `from_markdown` with panel fields and image roles kept (the `to_markdown` module docs list the few limits, such as blank lines in a caption).

```python
from artful import to_markdown, from_markdown

md = to_markdown(loaded, intervals)
# Show `md` to an LLM, let it edit panels, then parse its reply
# (here we parse `md` back unchanged):
edited_md = md
edited_sb, edited_intervals = from_markdown(edited_md)
save_storyboard(edited_sb, store, panel_intervals=edited_intervals)
```

The Markdown shape:

```markdown
# The Bells — v1

- asset_id: `song-asset-id-abc`
- style: noir, candlelight
- aspect: 16:9

## panel p1 [0.00..4.00]s

- framing: medium

Thor at the piano

![](composite.png){role="seed"}

## panel p2 [4.00..8.00]s

- framing: wide
- camera: slow push-in
- review_status: approved

Bells over winter sky
```

## Reviewing as a contact sheet (HTML)

```python
from artful import to_html

with open("storyboard.html", "w") as f:
    f.write(to_html(loaded, intervals))
```

`to_html` produces a self-contained HTML page with embedded styles and `<img>` tags pointing at each panel’s `path` / `url`. Open it in a browser to review.

## Data model

| Type         | What it is                                                                                                                                                                                                         |
|--------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `Storyboard` | Title, `asset_id` (the timeline), panels, style hint, aspect ratio.                                                                                                                                                |
| `PanelBody`  | One panel: `panel_id`, optional `shot_id`, images, caption, framing, camera, `transition_in`, notes. The interval lives on the lacing annotation’s reference, not in the body.                                     |
| `PanelImage` | One image for a panel — `artifact_id` (sha-256 lacing artifact ref), `url`, or `path`, plus a `role` — a free string, by convention `thumbnail` / `seed` / `reference` / `alternate`, not validated — and caption. |

All three forbid unknown fields (`extra="forbid"`); the two *body* models — `PanelBody` and `PanelImage` — are also frozen, so build new versions with `model_copy(update={...})`. Importing `artful` registers `PanelBody` against lacing under the body-schema URI `annot://schema/storyboard-panel/v1`, so `lacing.validate_body(...)` works out of the box.

## Why lacing-native?

Storyboards are an annotation problem: panels are intervals on a timeline with structured bodies. Rather than invent a new persistence layer, artful encodes each panel as a `lacing.Annotation` whose `body_schema_uri` is the panel schema. The benefits:

- **Allen interval algebra** for free: overlaps, gaps, adjacencies.
- **Multiple storyboards over the same asset** stay separate via the `tier` field on each annotation.
- **Provenance tracked across edits** through lacing’s `Provenance` model.
- **Format adapters** — read or write panels as TextGrid tiers, JAMS annotations, OTIO clips, Web Annotation JSON-LD, etc., via lacing.

A small `StoryboardMetaBody` schema (URI `annot://schema/storyboard-meta/v1`) carries title / style / aspect as a single timeless annotation alongside the panels.

## The shot schedule

Before there are panels there is a **shot schedule**: an ordered list of shots, each carrying the constraints a downstream planner must respect, and the advisory *risk flags* raised when those constraints collide with the chosen video model’s real limits.

```python
from artful import (
    RiskFlag,
    ShotEntry,
    ShotScheduleBody,
    save_shot_schedule,
    load_shot_schedule,
)

sched = ShotScheduleBody(
    schedule_id="sch-001",
    title="Scene 4 — the pub",
    model_id="fal-ai/bytedance/seedance/v1/pro/image-to-video",  # a reference
    aspect="16:9",
    resolution="720p",
    shots=(
        ShotEntry(
            shot_id="sh-01",
            description="Mairead pushes the door open.",
            characters=("Mairead",),
            shot_size="MS",
            duration_seconds_estimate=6.0,
            max_duration_seconds=8.0,
            max_characters_in_frame=1,
            take_budget=3,
            clump_id="pub-interior",
        ),
        ShotEntry(
            shot_id="sh-02",
            characters=("Mairead", "Declan"),
            duration_seconds_estimate=14.0,
            has_dialogue=True,
            risk_flags=(
                RiskFlag(
                    code="over_clip_cap",
                    message="~14s is over this model's ~10s clip cap.",
                    gotcha_id="seedance-clip-length-cap",
                ),
            ),
        ),
    ),
)

save_shot_schedule(sched, store, asset_id="song-asset-id-abc")
loaded = load_shot_schedule(store, asset_id="song-asset-id-abc")
```

Three sources of truth, deliberately kept apart:

| what                                                                                                                | who owns it                                                                                                                              |
|---------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------|
| What a **model** can do (`max_clip_seconds`, `single_character_recommended`, `supported_resolutions`, …)            | the model registry downstream — referenced here by `model_id`, **never copied**.                                                         |
| What a **shot** requires (`max_duration_seconds`, `max_characters_in_frame`, `aspect`, `resolution`, `take_budget`) | `ShotEntry`.                                                                                                                             |
| What happens when the two **collide**                                                                               | `RiskFlag` — a cached verdict, stamped with `advised_for_model_id` so a model change makes it visibly stale via `schedule.needs_advice`. |

Ordering is the tuple order of `shots` — there is deliberately no `order` field to disagree with it, and no `character_count` field to drift from `len(characters)`. Constraint defaults encode the safe choice: `allow_last_frame_anchor` is `False`, because anchoring both a first and a last frame contorts the subject mid-clip.

The schedule persists as a **single** timeless annotation under `annot://schema/shot-schedule/v1` — a schedule exists *before* times are pinned, which is exactly what `duration_seconds_estimate` is for.

## API surface

```python
from artful import (
    # data model
    Storyboard,
    PanelBody,
    PanelImage,
    ModelSheet,
    ShotScheduleBody,
    ShotEntry,
    RiskFlag,
    new_panel_id,
    new_shot_id,
    new_schedule_id,
    # persistence (round-trip with any lacing.IntervalAnnotationStore)
    save_storyboard,
    load_storyboard,
    panel_intervals_from_panels,
    save_shot_schedule,
    load_shot_schedule,
    load_shot_schedules,
    # exports
    to_markdown,
    from_markdown,
    to_html,
    # body-schema URIs
    PANEL_BODY_SCHEMA_URI,
    STORYBOARD_META_BODY_SCHEMA_URI,
    MODEL_SHEET_BODY_SCHEMA_URI,
    SHOT_SCHEDULE_BODY_SCHEMA_URI,
    StoryboardMetaBody,
)
```

PDF export is deferred to the optional `[pdf]` extra (reportlab).

## License

MIT


# api.html.md

# API reference

| [`artful`](_autosummary/artful.html.md#module-artful)   | artful — Storyboard data model and exporters.   |
|-------------------------------------------------------------------------|-------------------------------------------------|


# _autosummary/artful.html.md

# artful

artful — Storyboard data model and exporters.

A *storyboard* is a sequence of *panels* along a timeline. Each panel pins
an interval of the master asset (a song, video, podcast clip), optionally
points at a project shot, and carries one or more images plus directorial
annotations.

Panels are persisted as `lacing.Annotation` records with body schema
`annot://schema/storyboard-panel/v1`. That means a storyboard is queryable
with lacing’s full toolkit (Allen interval algebra, store backends, format
adapters) without artful having to reinvent any of it.

Alongside the storyboard, artful owns two storyboard-adjacent bodies:
[`ModelSheet`](_autosummary/artful.html.md#artful.ModelSheet) (a character’s canonical turnaround) and
[`ShotScheduleBody`](_autosummary/artful.html.md#artful.ShotScheduleBody) (the ordered, model-constraint-aware shot list
that precedes the panels — see [`artful.shot_schedule`](_autosummary/artful.shot_schedule.html.md#module-artful.shot_schedule)).

Public surface:

- [`Storyboard`](_autosummary/artful.html.md#artful.Storyboard), [`PanelBody`](_autosummary/artful.html.md#artful.PanelBody), [`PanelImage`](_autosummary/artful.html.md#artful.PanelImage) — Pydantic
  models for in-memory work.
- [`save_storyboard()`](_autosummary/artful.html.md#artful.save_storyboard) / [`load_storyboard()`](_autosummary/artful.html.md#artful.load_storyboard) — round-trip with any
  `lacing.IntervalAnnotationStore`.
- [`to_markdown()`](_autosummary/artful.html.md#artful.to_markdown) / [`from_markdown()`](_autosummary/artful.html.md#artful.from_markdown) — round-trip Markdown
  (the canonical format for LLM authoring).
- [`to_html()`](_autosummary/artful.html.md#artful.to_html) — self-contained HTML contact sheet for review.
- [`ShotScheduleBody`](_autosummary/artful.html.md#artful.ShotScheduleBody), [`ShotEntry`](_autosummary/artful.html.md#artful.ShotEntry), [`RiskFlag`](_autosummary/artful.html.md#artful.RiskFlag) +
  [`save_shot_schedule()`](_autosummary/artful.html.md#artful.save_shot_schedule) / [`load_shot_schedule()`](_autosummary/artful.html.md#artful.load_shot_schedule) — the shot
  > schedule and its store round-trip.

### Functions

| [`from_markdown`](_autosummary/artful.html.md#artful.from_markdown)(text)                                | Parse [`to_markdown()`](_autosummary/artful.html.md#artful.to_markdown)'s output back into a Storyboard + intervals.                          |
|-----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------|
| [`load_shot_schedule`](_autosummary/artful.html.md#artful.load_shot_schedule)(store, \*, asset_id[, ...])     | One schedule, or None when there is no match.                                                                                              |
| [`load_shot_schedules`](_autosummary/artful.html.md#artful.load_shot_schedules)(store, \*, asset_id[, tier])   | Every schedule in `store` for `asset_id` / `tier`, in store order.                                                                         |
| [`load_storyboard`](_autosummary/artful.html.md#artful.load_storyboard)(store, \*, asset_id[, tier])       | Read panels from `store` and reconstruct a [`Storyboard`](_autosummary/artful.html.md#artful.Storyboard).                                    |
| [`new_panel_id`](_autosummary/artful.html.md#artful.new_panel_id)([prefix])                             | Generate a fresh short panel id (e.g. `"p3f7c1"`).                                                                                         |
| [`is_valid_panel_id`](_autosummary/artful.html.md#artful.is_valid_panel_id)(value)                           | Whether `value` is a panel id every panel route can carry: the federation's one id-slug rule (`lacing.is_id_slug()`, reeleehq/lacing#165). |
| [`check_panel_id`](_autosummary/artful.html.md#artful.check_panel_id)(value)                              | `value` if [`is_valid_panel_id()`](_autosummary/artful.html.md#artful.is_valid_panel_id), else `ValueError` naming the rule.                        |
| [`new_schedule_id`](_autosummary/artful.html.md#artful.new_schedule_id)([prefix])                          | Generate a fresh short schedule id (e.g. `"sch3f7c1"`).                                                                                    |
| [`new_shot_id`](_autosummary/artful.html.md#artful.new_shot_id)([prefix])                              | Generate a fresh short shot id (e.g. `"sh3f7c1"`).                                                                                         |
| [`panel_intervals_from_panels`](_autosummary/artful.html.md#artful.panel_intervals_from_panels)(panels)                | Convenience: build the panel_intervals dict for [`save_storyboard()`](_autosummary/artful.html.md#artful.save_storyboard).                        |
| [`save_shot_schedule`](_autosummary/artful.html.md#artful.save_shot_schedule)(schedule, store, \*, asset_id)  | Persist `schedule` into `store` as one timeless annotation.                                                                                |
| [`save_storyboard`](_autosummary/artful.html.md#artful.save_storyboard)(storyboard, store, \*, ...[, ...]) | Persist `storyboard` into `store`.                                                                                                         |
| [`to_html`](_autosummary/artful.html.md#artful.to_html)(storyboard[, panel_intervals])             | Render a self-contained HTML contact sheet.                                                                                                |
| [`to_markdown`](_autosummary/artful.html.md#artful.to_markdown)(storyboard[, panel_intervals])         | Render `storyboard` as Markdown.                                                                                                           |

### Classes

| [`ModelSheet`](_autosummary/artful.html.md#artful.ModelSheet)(\*, character_ref_id, sheet_id[, ...])   | The body of a model-sheet annotation — a character's canonical turnaround, expression set, and supporting metadata.   |
|------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------|
| [`PanelBody`](_autosummary/artful.html.md#artful.PanelBody)(\*, panel_id[, shot_id, images, ...])     | The body of a storyboard-panel annotation.                                                                            |
| [`PanelImage`](_autosummary/artful.html.md#artful.PanelImage)(\*[, artifact_id, asset_id, url, ...])   | One image associated with a panel.                                                                                    |
| [`RiskFlag`](_autosummary/artful.html.md#artful.RiskFlag)(\*, code[, message, severity, gotcha_id])  | One advisory warning attached to a shot (or to the whole schedule).                                                   |
| [`ShotEntry`](_autosummary/artful.html.md#artful.ShotEntry)(\*, shot_id[, panel_id, beat_id, ...])    | One row of a shot schedule: what to shoot, and what bounds it.                                                        |
| [`ShotScheduleBody`](_autosummary/artful.html.md#artful.ShotScheduleBody)(\*, schedule_id[, title, ...])     | The body of a shot-schedule annotation — the ordered shot list.                                                       |
| [`Storyboard`](_autosummary/artful.html.md#artful.Storyboard)(\*[, title, panels, style, aspect])      | A typed view over a sequence of panel annotations.                                                                    |
| [`StoryboardMetaBody`](_autosummary/artful.html.md#artful.StoryboardMetaBody)(\*[, title, style, aspect])      | Body of the annotation that stores a storyboard's title, style and aspect.                                            |

### *class* artful.ModelSheet(\*, character_ref_id, sheet_id, canonical_views=<factory>, expression_set=<factory>, costume_set=<factory>, palette_anchors=<factory>, distinguishing_features=<factory>, head_to_body_ratio=None, do_not_do=<factory>, age_progression=<factory>, prop_interactions=<factory>, voice_personality_notes=None)

Bases: `BaseModel`

The body of a model-sheet annotation — a character’s canonical
turnaround, expression set, and supporting metadata.

Produced by `character_to_modelsheet.<flavor>.<model>` (spec §7.4).
Lives in artful (next to PanelBody) because it is a storyboard-adjacent
asset: model sheets feed into per-panel renders as reference images,
and the inspector surfaces them alongside the panels they conditioned.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### *class* artful.PanelBody(\*, panel_id, shot_id=None, images=<factory>, caption='', framing='', camera='', transition_in='cut', notes='', review_status='unreviewed', active_image_index=0, moment_caption=None, moment_heuristic=None, moment_timing=None, moment_focal_character_ref=None, split_from_beat_id=None, split_index=None, split_total=None, split_reason=None, shot_size=None, angle=None, movement=None, duration_seconds_estimate=None, duration_source=None, duration_confidence=None, duration_model_version=None)

Bases: `BaseModel`

The body of a storyboard-panel annotation.

Persisted as the `body` dict of a `lacing.Annotation` whose
`body_schema_uri` is `PANEL_BODY_SCHEMA_URI`.

The annotation’s `reference` (a `lacing.MediaRef`) carries the
interval — i.e. the time span this panel covers — so we don’t duplicate
interval information here.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### *class* artful.PanelImage(`*`, artifact_id=None, asset_id=None, url=None, path=None, role='thumbnail', caption='')

Bases: `BaseModel`

One image associated with a panel.

Either an `artifact_id` (pointing into lacing’s Artifact registry by
content hash) or a direct `url` / `path` is required. `role`
distinguishes “this is the thumbnail you show on the contact sheet”
from “this is the seed image for the renderer.”

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### *class* artful.RiskFlag(`*`, code, message='', severity='warn', gotcha_id=None)

Bases: `BaseModel`

One advisory warning attached to a shot (or to the whole schedule).

A *cached verdict*, not a constraint: it records that this shot’s
requirements collided with the limits of the model named by
`ShotScheduleBody.advised_for_model_id`. Re-advise after
changing the model — [`ShotScheduleBody.needs_advice`](_autosummary/artful.html.md#artful.ShotScheduleBody.needs_advice) says when.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### *class* artful.ShotEntry(\*, shot_id, panel_id=None, beat_id=None, description='', characters=<factory>, shot_size=None, angle=None, movement=None, duration_seconds_estimate=None, duration_source=None, max_duration_seconds=None, max_characters_in_frame=None, aspect=None, resolution=None, allow_last_frame_anchor=False, has_dialogue=False, has_action=False, take_budget=None, clump_id=None, risk_flags=<factory>, notes='')

Bases: `BaseModel`

One row of a shot schedule: what to shoot, and what bounds it.

Position in `ShotScheduleBody.shots` **is** the shot’s order —
there is deliberately no `order` field to disagree with it.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### *class* artful.ShotScheduleBody(\*, schedule_id, title='', model_id=None, advised_for_model_id=None, aspect='16:9', resolution=None, shots=<factory>, risk_flags=<factory>, notes='')

Bases: `BaseModel`

The body of a shot-schedule annotation — the ordered shot list.

The annotation’s `reference` carries the `asset_id` this schedule
plans, so it is not duplicated here (same split as
[`artful.PanelBody`](_autosummary/artful.html.md#artful.PanelBody)).

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

#### *property* needs_advice *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

True when the risk flags do not (or no longer) match `model_id`.

A schedule with no `model_id` cannot be advised, so it never
*needs* advice; one whose model changed since it was advised always
does.

#### shot(shot_id)

The entry with `shot_id`, or None. Mirrors `Storyboard.panel`.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ShotEntry`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotEntry)]

### *class* artful.Storyboard(\*, title='', asset_id, panels=<factory>, style='', aspect='16:9')

Bases: `BaseModel`

A typed view over a sequence of panel annotations.

Storyboards are *constructed* from in-memory data and *persisted* by
writing each panel as a lacing `Annotation`. Use the helpers in
[`artful.store`](_autosummary/artful.store.html.md#module-artful.store) to round-trip with a lacing store.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid'}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

#### panel(panel_id)

Return the panel with `panel_id`, or `None` if there is none.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`PanelBody`](_autosummary/artful.schema.html.md#artful.schema.PanelBody)]

### *class* artful.StoryboardMetaBody(`*`, title='', style='', aspect='16:9')

Bases: `BaseModel`

Body of the annotation that stores a storyboard’s title, style and aspect.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### artful.check_panel_id(value)

`value` if [`is_valid_panel_id()`](_autosummary/artful.html.md#artful.is_valid_panel_id), else `ValueError` naming the rule.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### artful.from_markdown(text)

Parse [`to_markdown()`](_autosummary/artful.html.md#artful.to_markdown)’s output back into a Storyboard + intervals.

Lines that don’t match a known shape are appended to the current panel’s
caption. Panels without an interval in the heading are returned with
no entry in the intervals dict (caller can pin them later). A field value
the schema does not accept is dropped, and an image without a role mark
has the default role.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Storyboard`](_autosummary/artful.schema.html.md#artful.schema.Storyboard), [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), `TimeInterval`]]

### artful.is_valid_panel_id(value)

Whether `value` is a panel id every panel route can carry: the
federation’s one id-slug rule (`lacing.is_id_slug()`, reeleehq/lacing#165).

```pycon
>>> is_valid_panel_id("p3f7c1"), is_valid_panel_id("p07-copy"), is_valid_panel_id("1.a_b")
(True, True, True)
>>> is_valid_panel_id("x/y"), is_valid_panel_id(".."), is_valid_panel_id(""), is_valid_panel_id(None)
(False, False, False, False)
>>> is_valid_panel_id("p1\n")  # a trailing newline is not a path segment
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### artful.load_shot_schedule(store, `*`, asset_id, schedule_id=None, tier='shot-schedule')

One schedule, or None when there is no match.

Saves append (see [`save_shot_schedule()`](_autosummary/artful.html.md#artful.save_shot_schedule)), so a store can hold
several revisions of one schedule. This returns the **latest** match:
the last one in store order. With `schedule_id` given, the latest
revision of that schedule; without it, the latest schedule for
`asset_id` / `tier` — convenient for the one-schedule-per-asset
case. Use [`load_shot_schedules()`](_autosummary/artful.html.md#artful.load_shot_schedules) to see every revision.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ShotScheduleBody`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotScheduleBody)]

### artful.load_shot_schedules(store, `*`, asset_id, tier='shot-schedule')

Every schedule in `store` for `asset_id` / `tier`, in store order.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`ShotScheduleBody`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotScheduleBody)]

### artful.load_storyboard(store, `*`, asset_id, tier='storyboard')

Read panels from `store` and reconstruct a [`Storyboard`](_autosummary/artful.html.md#artful.Storyboard).

Filters by `tier` (default `"storyboard"`) and `asset_id` (so a
store holding multiple storyboards over multiple assets stays clean).
Panels are returned ordered by interval start.

* **Return type:**
  [`Storyboard`](_autosummary/artful.schema.html.md#artful.schema.Storyboard)

### artful.new_panel_id(prefix='p')

Generate a fresh short panel id (e.g. `"p3f7c1"`).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### artful.new_schedule_id(prefix='sch')

Generate a fresh short schedule id (e.g. `"sch3f7c1"`).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### artful.new_shot_id(prefix='sh')

Generate a fresh short shot id (e.g. `"sh3f7c1"`).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### artful.panel_intervals_from_panels(panels)

Convenience: build the panel_intervals dict for [`save_storyboard()`](_autosummary/artful.html.md#artful.save_storyboard).

Takes an iterable of `(panel_id, start_s, end_s)` triples. Returns a
dict keyed by panel_id with TimeInterval values.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), `TimeInterval`]

### artful.save_shot_schedule(schedule, store, `*`, asset_id, tier='shot-schedule', was_attributed_to='user:unknown', was_generated_by='agent:artful')

Persist `schedule` into `store` as one timeless annotation.

Like [`artful.save_storyboard()`](_autosummary/artful.html.md#artful.save_storyboard) this *appends* — saving twice adds
a second annotation rather than replacing the first, so a store can
hold a schedule’s revision history. Use `tier` (or `schedule_id`)
to tell revisions apart on load.

* **Parameters:**
  * **schedule** ([`ShotScheduleBody`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotScheduleBody)) – The [`ShotScheduleBody`](_autosummary/artful.html.md#artful.ShotScheduleBody) to persist.
  * **store** (`IntervalAnnotationStore`) – Any `lacing.IntervalAnnotationStore`.
  * **asset_id** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The asset this schedule plans (goes on the annotation’s
    `reference`, not into the body).
  * **tier** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Tier name for the persisted annotation.
  * **was_generated_by** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Provenance fields.
* **Return type:**
  `Annotation`
* **Returns:**
  The persisted `lacing.Annotation`.

### artful.save_storyboard(storyboard, store, `*`, panel_intervals, tier='storyboard', was_attributed_to='user:unknown', was_generated_by='agent:artful')

Persist `storyboard` into `store`.

* **Parameters:**
  * **storyboard** ([`Storyboard`](_autosummary/artful.schema.html.md#artful.schema.Storyboard)) – The [`Storyboard`](_autosummary/artful.html.md#artful.Storyboard) to persist.
  * **store** (`IntervalAnnotationStore`) – A lacing store (any `IntervalAnnotationStore`).
  * **panel_intervals** ([`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), `TimeInterval`]) – Per-panel-id mapping to a `lacing.TimeInterval`.
    Required because [`PanelBody`](_autosummary/artful.html.md#artful.PanelBody) itself does not carry the
    interval (it lives on the annotation’s reference); the caller must
    tell us which time span each panel covers.
  * **tier** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Tier name for the persisted annotations. Defaults to
    `"storyboard"` so multiple storyboards over the same asset can
    be distinguished by tier.
  * **was_generated_by** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Provenance fields applied to
    every persisted annotation.
* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[`Annotation`]
* **Returns:**
  The list of persisted `Annotation` instances (panels, then meta).

### artful.to_html(storyboard, panel_intervals=None)

Render a self-contained HTML contact sheet.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### artful.to_markdown(storyboard, panel_intervals=None)

Render `storyboard` as Markdown.

If `panel_intervals` is given, each panel’s heading includes its
`[start..end]s` interval. If not, only ids are shown — useful when
the intervals haven’t been pinned yet.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### Modules

| [`exports`](_autosummary/artful.exports.html.md#module-artful.exports)             | Storyboard exporters: Markdown ↔ HTML ↔ Storyboard.                                              |
|--------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------|
| [`schema`](_autosummary/artful.schema.html.md#module-artful.schema)               | Storyboard schema — typed Panels along a timeline, lacing-native.                                |
| [`shot_schedule`](_autosummary/artful.shot_schedule.html.md#module-artful.shot_schedule) | Shot schedule — an ordered, model-constraint-aware shot list.                                    |
| [`store`](_autosummary/artful.store.html.md#module-artful.store)                 | Round-trip a [`Storyboard`](_autosummary/artful.html.md#artful.Storyboard) through a lacing store. |


# _autosummary/artful.exports.html.md

# artful.exports

Storyboard exporters: Markdown ↔ HTML ↔ Storyboard.

Three forms supported today:

- [`to_markdown()`](_autosummary/artful.exports.html.md#artful.exports.to_markdown) / [`from_markdown()`](_autosummary/artful.exports.html.md#artful.exports.from_markdown) — round-trippable plain text
  for editor-friendly hand authoring + LLM consumption. Markdown is the
  canonical “give an LLM a storyboard to read or write” format.
- [`to_html()`](_autosummary/artful.exports.html.md#artful.exports.to_html) — a self-contained HTML contact sheet for review in a
  browser; embeds <img> tags pointing at the panels’ urls / paths.

PDF export is deferred (needs reportlab; lives behind the `[pdf]` extra).

Each panel renders the same fields: panel id, time interval, framing, camera,
caption, image refs, notes. In Markdown every other panel field that is not at its
default (review status, active image, durations, moment and split fields) gets a
`- field: value` line, and an image whose role is not the default one a
`{role="seed"}` mark. Round-trip-safe means: `from_markdown(to_markdown(s))`
preserves every field, with these limits: a caption comes back without its blank lines,
every other text comes back on one line, interval ends are rounded to 0.01 s, and an
image keeps one of its `artifact_id` / `path` / `url` (one that has only an
`asset_id` is left out; a url whose scheme is not http, https, s3 or gs comes back
as a path, and a path that starts like a url or with `artifact:` as that). Spaces at
the ends of a text go, an empty title becomes “Storyboard”, an empty transition “cut”.

### Functions

| [`from_markdown`](_autosummary/artful.exports.html.md#artful.exports.from_markdown)(text)                        | Parse [`to_markdown()`](_autosummary/artful.exports.html.md#artful.exports.to_markdown)'s output back into a Storyboard + intervals.   |
|---------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------|
| [`to_html`](_autosummary/artful.exports.html.md#artful.exports.to_html)(storyboard[, panel_intervals])     | Render a self-contained HTML contact sheet.                                                                         |
| [`to_markdown`](_autosummary/artful.exports.html.md#artful.exports.to_markdown)(storyboard[, panel_intervals]) | Render `storyboard` as Markdown.                                                                                    |

### artful.exports.from_markdown(text)

Parse [`to_markdown()`](_autosummary/artful.exports.html.md#artful.exports.to_markdown)’s output back into a Storyboard + intervals.

Lines that don’t match a known shape are appended to the current panel’s
caption. Panels without an interval in the heading are returned with
no entry in the intervals dict (caller can pin them later). A field value
the schema does not accept is dropped, and an image without a role mark
has the default role.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`Storyboard`](_autosummary/artful.schema.html.md#artful.schema.Storyboard), [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), `TimeInterval`]]

### artful.exports.to_html(storyboard, panel_intervals=None)

Render a self-contained HTML contact sheet.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### artful.exports.to_markdown(storyboard, panel_intervals=None)

Render `storyboard` as Markdown.

If `panel_intervals` is given, each panel’s heading includes its
`[start..end]s` interval. If not, only ids are shown — useful when
the intervals haven’t been pinned yet.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/artful.schema.html.md

# artful.schema

Storyboard schema — typed Panels along a timeline, lacing-native.

A *storyboard* is a sequence of *panels*. Each panel:

- Spans a time interval on a project’s master timeline (song time, scene
  time, podcast clip time).
- Optionally points at a shot (or other unit) in the project graph.
- Carries one or more *image references* — generated stills, hand drawings,
  screenshots, or pointers to a `lacing.Artifact` in storage.
- Carries directorial annotations: caption, framing, camera, transition,
  notes.

Panels are persisted as `lacing.Annotation` records with body schema
`annot://schema/storyboard-panel/v1`, registered into lacing on package
import. That means a storyboard is queryable, exportable, and round-trippable
through every adapter lacing already supports (TextGrid, EAF, JAMS, OTIO,
WebVTT, Web Annotation), with provenance tracked across edits.

A storyboard is **not** the rendered video — it’s the panels-along-a-timeline
plan that drives the renderer. Use cases:

- A human draws or arranges panels; an agent renders the panel images via
  `nw.render_storyboard_images`.
- An agent generates panels from a script; a human reviews them as a PDF.
- The same panel data populates both a printed contact sheet and the
  i2v / composite_lipsync seed images for downstream rendering.

### Module Attributes

| [`ReviewStatus`](_autosummary/artful.schema.html.md#artful.schema.ReviewStatus)     | Review status of a storyboard panel.                                                                                                                                                                                    |
|-------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`MomentHeuristic`](_autosummary/artful.schema.html.md#artful.schema.MomentHeuristic)  | Spec §7.2 iconic-frame heuristics.                                                                                                                                                                                      |
| [`MomentTiming`](_autosummary/artful.schema.html.md#artful.schema.MomentTiming)     | Spec §7.2 — where in the implied motion the depicted frame sits.                                                                                                                                                        |
| [`ShotSize`](_autosummary/artful.schema.html.md#artful.schema.ShotSize)         | Spec §6.3 shot-size taxonomy.                                                                                                                                                                                           |
| [`Angle`](_autosummary/artful.schema.html.md#artful.schema.Angle)            | Spec §6.3 / §9.3 angle taxonomy.                                                                                                                                                                                        |
| [`Movement`](_autosummary/artful.schema.html.md#artful.schema.Movement)         | Spec §6.3 movement taxonomy.                                                                                                                                                                                            |
| [`DurationSource`](_autosummary/artful.schema.html.md#artful.schema.DurationSource)   | Spec §7.5 — provenance of a panel's duration field.                                                                                                                                                                     |
| [`PANEL_ID_PATTERN`](_autosummary/artful.schema.html.md#artful.schema.PANEL_ID_PATTERN) | A panel id is one URL path segment on every panel route a host serves (`/panels/{panel_id}/…`), and hosts derive file names from it, so it is a slug: ASCII letters, digits and `._-`, starting with a letter or digit. |
| [`STORED_PANEL`](_autosummary/artful.schema.html.md#artful.schema.STORED_PANEL)     | The validation context for reading a STORED panel body back: `PanelBody.model_validate(body, context=STORED_PANEL)`.                                                                                                    |
| [`ImageUrlMap`](_autosummary/artful.schema.html.md#artful.schema.ImageUrlMap)      | Canonical model-sheet views (spec §7.4 conventions).                                                                                                                                                                    |

### Functions

| [`check_panel_id`](_autosummary/artful.schema.html.md#artful.schema.check_panel_id)(value)    | `value` if [`is_valid_panel_id()`](_autosummary/artful.schema.html.md#artful.schema.is_valid_panel_id), else `ValueError` naming the rule.                        |
|---------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------|
| [`is_valid_panel_id`](_autosummary/artful.schema.html.md#artful.schema.is_valid_panel_id)(value) | Whether `value` is a panel id every panel route can carry: the federation's one id-slug rule (`lacing.is_id_slug()`, reeleehq/lacing#165). |
| [`new_panel_id`](_autosummary/artful.schema.html.md#artful.schema.new_panel_id)([prefix])   | Generate a fresh short panel id (e.g. `"p3f7c1"`).                                                                                         |

### Classes

| [`ModelSheet`](_autosummary/artful.schema.html.md#artful.schema.ModelSheet)(\*, character_ref_id, sheet_id[, ...])   | The body of a model-sheet annotation — a character's canonical turnaround, expression set, and supporting metadata.   |
|------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------|
| [`PanelBody`](_autosummary/artful.schema.html.md#artful.schema.PanelBody)(\*, panel_id[, shot_id, images, ...])     | The body of a storyboard-panel annotation.                                                                            |
| [`PanelImage`](_autosummary/artful.schema.html.md#artful.schema.PanelImage)(\*[, artifact_id, asset_id, url, ...])   | One image associated with a panel.                                                                                    |
| [`Storyboard`](_autosummary/artful.schema.html.md#artful.schema.Storyboard)(\*[, title, panels, style, aspect])      | A typed view over a sequence of panel annotations.                                                                    |

### artful.schema.Angle

Spec §6.3 / §9.3 angle taxonomy. Controlled vocabulary — distinct from the
free-text `PanelBody.camera` field.

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘EYE_LEVEL’, ‘HIGH’, ‘LOW’, ‘DUTCH’, ‘BIRDS_EYE’, ‘WORMS_EYE’, ‘PROFILE’, ‘THREE_QUARTER’, ‘OTS’, ‘POV’]

### artful.schema.DurationSource

Spec §7.5 — provenance of a panel’s duration field. `manual`
indicates the user overrode the estimate.

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘estimate’, ‘from_voiceover’, ‘from_clip’, ‘manual’]

### artful.schema.ImageUrlMap

Canonical model-sheet views (spec §7.4 conventions).

alias of `Annotated`[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[`_K`, [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], `Location`(kind=url)]

### *class* artful.schema.ModelSheet(\*, character_ref_id, sheet_id, canonical_views=<factory>, expression_set=<factory>, costume_set=<factory>, palette_anchors=<factory>, distinguishing_features=<factory>, head_to_body_ratio=None, do_not_do=<factory>, age_progression=<factory>, prop_interactions=<factory>, voice_personality_notes=None)

Bases: `BaseModel`

The body of a model-sheet annotation — a character’s canonical
turnaround, expression set, and supporting metadata.

Produced by `character_to_modelsheet.<flavor>.<model>` (spec §7.4).
Lives in artful (next to PanelBody) because it is a storyboard-adjacent
asset: model sheets feed into per-panel renders as reference images,
and the inspector surfaces them alongside the panels they conditioned.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### artful.schema.MomentHeuristic

Spec §7.2 iconic-frame heuristics. `entry_for_clip` is the
mandatory choice for `ai_cinematic_clip` output intents (where the
video model interpolates forward from the depicted frame).

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘decisive_composition’, ‘apex_of_action’, ‘just_before_recognition’, ‘held_breath’, ‘reaction_not_action’, ‘entry_for_clip’, ‘expression_over_action’, ‘silhouette_test’, ‘eyeline_contact’]

### artful.schema.MomentTiming

Spec §7.2 — where in the implied motion the depicted frame sits.

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘entry’, ‘mid’, ‘apex’, ‘exit’]

### artful.schema.Movement

Spec §6.3 movement taxonomy. `LOCKED` is the default in practice.

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘LOCKED’, ‘PAN’, ‘TILT’, ‘DOLLY_IN’, ‘DOLLY_OUT’, ‘TRUCK’, ‘PEDESTAL’, ‘ZOOM’, ‘CRANE’, ‘HANDHELD’, ‘WHIP_PAN’, ‘DOLLY_ZOOM’]

### artful.schema.PANEL_ID_PATTERN *= '[A-Za-z0-9][A-Za-z0-9._-]\*'*

A panel id is one URL path segment on every panel route a host serves
(`/panels/{panel_id}/…`), and hosts derive file names from it, so it is a
slug: ASCII letters, digits and `._-`, starting with a letter or digit. That
excludes `/` (`%2F` is decoded before routing), and the `.` / `..`
segments clients collapse (reeleehq/reelee#930). Minted ids
([`new_panel_id()`](_autosummary/artful.schema.html.md#artful.schema.new_panel_id)) satisfy it.

### *class* artful.schema.PanelBody(\*, panel_id, shot_id=None, images=<factory>, caption='', framing='', camera='', transition_in='cut', notes='', review_status='unreviewed', active_image_index=0, moment_caption=None, moment_heuristic=None, moment_timing=None, moment_focal_character_ref=None, split_from_beat_id=None, split_index=None, split_total=None, split_reason=None, shot_size=None, angle=None, movement=None, duration_seconds_estimate=None, duration_source=None, duration_confidence=None, duration_model_version=None)

Bases: `BaseModel`

The body of a storyboard-panel annotation.

Persisted as the `body` dict of a `lacing.Annotation` whose
`body_schema_uri` is `PANEL_BODY_SCHEMA_URI`.

The annotation’s `reference` (a `lacing.MediaRef`) carries the
interval — i.e. the time span this panel covers — so we don’t duplicate
interval information here.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### *class* artful.schema.PanelImage(`*`, artifact_id=None, asset_id=None, url=None, path=None, role='thumbnail', caption='')

Bases: `BaseModel`

One image associated with a panel.

Either an `artifact_id` (pointing into lacing’s Artifact registry by
content hash) or a direct `url` / `path` is required. `role`
distinguishes “this is the thumbnail you show on the contact sheet”
from “this is the seed image for the renderer.”

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### artful.schema.ReviewStatus

Review status of a storyboard panel. Defaults to `"unreviewed"`;
the FE Kanban view + per-panel review badge consume this. v0.3
persisted-review-status field — backward-compatible (existing dump
files without the field get the default).

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘unreviewed’, ‘approved’, ‘needs-revision’, ‘rejected’]

### artful.schema.STORED_PANEL *= mappingproxy({'artful.stored_panel': True})*

The validation context for reading a STORED panel body back:
`PanelBody.model_validate(body, context=STORED_PANEL)`. A stored id is not
re-checked, so a panel written before the rule existed still loads; every other
construction checks it. Read-only, and its key is namespaced so no other model’s
validator reads it.

### artful.schema.ShotSize

Spec §6.3 shot-size taxonomy. Controlled vocabulary — distinct from the
free-text `PanelBody.framing` field. This is the single source of truth
for the storyboard-panel schema; its consumers (`reelee.bodies.panel_draft`,
`reelee.transforms.beat_to_panel`) import these vocabularies from here, so the
shot-grammar advisor and the panel body share one vocabulary.

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘ECU’, ‘CU’, ‘MCU’, ‘MS’, ‘MWS’, ‘WS’, ‘LS’, ‘ELS’, ‘INSERT’, ‘TWO_SHOT’, ‘THREE_SHOT’, ‘GROUP’, ‘MASTER’]

### *class* artful.schema.Storyboard(\*, title='', asset_id, panels=<factory>, style='', aspect='16:9')

Bases: `BaseModel`

A typed view over a sequence of panel annotations.

Storyboards are *constructed* from in-memory data and *persisted* by
writing each panel as a lacing `Annotation`. Use the helpers in
[`artful.store`](_autosummary/artful.store.html.md#module-artful.store) to round-trip with a lacing store.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid'}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

#### panel(panel_id)

Return the panel with `panel_id`, or `None` if there is none.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`PanelBody`](_autosummary/artful.schema.html.md#artful.schema.PanelBody)]

### artful.schema.check_panel_id(value)

`value` if [`is_valid_panel_id()`](_autosummary/artful.schema.html.md#artful.schema.is_valid_panel_id), else `ValueError` naming the rule.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### artful.schema.is_valid_panel_id(value)

Whether `value` is a panel id every panel route can carry: the
federation’s one id-slug rule (`lacing.is_id_slug()`, reeleehq/lacing#165).

```pycon
>>> is_valid_panel_id("p3f7c1"), is_valid_panel_id("p07-copy"), is_valid_panel_id("1.a_b")
(True, True, True)
>>> is_valid_panel_id("x/y"), is_valid_panel_id(".."), is_valid_panel_id(""), is_valid_panel_id(None)
(False, False, False, False)
>>> is_valid_panel_id("p1\n")  # a trailing newline is not a path segment
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### artful.schema.new_panel_id(prefix='p')

Generate a fresh short panel id (e.g. `"p3f7c1"`).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/artful.shot_schedule.html.md

# artful.shot_schedule

Shot schedule — an ordered, model-constraint-aware shot list.

A *shot schedule* is the planning document that sits between a scene
breakdown and a storyboard: an ordered list of shots, each carrying the
constraints a downstream planner must respect (clip-length cap, how many
characters may share the frame, aspect / resolution, how many takes the
shot is allowed to burn) plus the advisory *risk flags* raised when those
constraints collide with the chosen video model’s real limits.

Persisted as a **single** `lacing.Annotation` with body schema
`annot://schema/shot-schedule/v1`. One annotation, not one per shot,
because a schedule exists *before* times are pinned — the ordering is the
tuple order of `ShotScheduleBody.shots`, not an interval sort.

## Three sources of truth, deliberately kept apart

| what                   | who owns it                                                                                                                                                                                                                                                  |
|------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| what a *model* can do  | `falaw`’s model registry<br/>(`max_clip_seconds`,<br/>`single_character_recommended`,<br/>`supported_resolutions`, …). Referenced<br/>here by `ShotScheduleBody.model_id`<br/>— **never copied**.                                                            |
| what a *shot* requires | this schema (`max_duration_seconds`,<br/>`max_characters_in_frame`, `aspect`,<br/>`resolution`, `take_budget`).                                                                                                                                              |
| what happens when they | [`RiskFlag`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.RiskFlag) — the cached verdict of                                                                                                                                                                            |
| collide                | comparing the two. Computed by reelee’s<br/>shot advisor; stamped with<br/>`ShotScheduleBody.advised_for_model_id`<br/>so a model change makes the flags visibly<br/>stale ([`ShotScheduleBody.needs_advice`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotScheduleBody.needs_advice)). |

Vocabulary is shared, not re-invented: shot grammar (`shot_size` /
`angle` / `movement`) reuses the controlled taxonomies defined in
[`artful.schema`](_autosummary/artful.schema.html.md#module-artful.schema); `duration_seconds_estimate` / `duration_source`
reuse the names already on [`artful.PanelBody`](_autosummary/artful.html.md#artful.PanelBody); characters are named
by their `character-ref` name (the schema for `character-ref/v1` lives
in `nw`), matching `artful.PanelBody.moment_focal_character_ref`;
and `RiskFlag.gotcha_id` points into reelee’s tool-gotchas registry
rather than restating the mitigation prose here.

Plan vs realization: when a shot entry names a `panel_id` / `shot_id`,
those annotations are authoritative for the *realized* shot. The grammar
fields here are the *planned* values — what the schedule intends before a
panel exists.

### Module Attributes

| [`SHOT_SCHEDULE_TIER`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.SHOT_SCHEDULE_TIER)   | Default lacing tier for persisted schedules — so several schedules over one asset (a draft and a revision, say) stay distinguishable by tier.   |
|-----------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------|
| [`RiskCode`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.RiskCode)             | Controlled vocabulary of advisory flags a shot advisor may raise.                                                                               |
| [`RiskSeverity`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.RiskSeverity)         | Matches the reelee shot advisor's `ShotWarning.severity` exactly.                                                                               |

### Functions

| [`load_shot_schedule`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.load_shot_schedule)(store, \*, asset_id[, ...])    | One schedule, or None when there is no match.                      |
|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------|
| [`load_shot_schedules`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.load_shot_schedules)(store, \*, asset_id[, tier])  | Every schedule in `store` for `asset_id` / `tier`, in store order. |
| [`new_schedule_id`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.new_schedule_id)([prefix])                         | Generate a fresh short schedule id (e.g. `"sch3f7c1"`).            |
| [`new_shot_id`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.new_shot_id)([prefix])                             | Generate a fresh short shot id (e.g. `"sh3f7c1"`).                 |
| [`save_shot_schedule`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.save_shot_schedule)(schedule, store, \*, asset_id) | Persist `schedule` into `store` as one timeless annotation.        |

### Classes

| [`RiskFlag`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.RiskFlag)(\*, code[, message, severity, gotcha_id])   | One advisory warning attached to a shot (or to the whole schedule).   |
|-------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------|
| [`ShotEntry`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotEntry)(\*, shot_id[, panel_id, beat_id, ...])     | One row of a shot schedule: what to shoot, and what bounds it.        |
| [`ShotScheduleBody`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotScheduleBody)(\*, schedule_id[, title, ...])      | The body of a shot-schedule annotation — the ordered shot list.       |

### artful.shot_schedule.RiskCode

Controlled vocabulary of advisory flags a shot advisor may raise.

`over_clip_cap` and `multi_character` are **the same strings** the
reelee shot advisor already emits as `ShotWarning.code`; do not rename
them — one code vocabulary across the federation, not two. The rest name
pitfalls that are already curated entries in reelee’s tool-gotchas
registry (`seedance-first-last-frame-contortion`,
`seedance-dialogue-plus-action-degrades`, `regen-full-price`,
`resolution-cost-tradeoff`, `aspect-ratio-crop-surprise`).

Closed vocabulary, per artful convention: adding a code is an additive
schema change, made deliberately.

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘over_clip_cap’, ‘multi_character’, ‘first_last_frame’, ‘dialogue_plus_action’, ‘over_take_budget’, ‘unsupported_resolution’, ‘mixed_aspect_ratios’]

### *class* artful.shot_schedule.RiskFlag(`*`, code, message='', severity='warn', gotcha_id=None)

Bases: `BaseModel`

One advisory warning attached to a shot (or to the whole schedule).

A *cached verdict*, not a constraint: it records that this shot’s
requirements collided with the limits of the model named by
`ShotScheduleBody.advised_for_model_id`. Re-advise after
changing the model — [`ShotScheduleBody.needs_advice`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotScheduleBody.needs_advice) says when.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### artful.shot_schedule.RiskSeverity

Matches the reelee shot advisor’s `ShotWarning.severity` exactly.

alias of [`Literal`](https://docs.python.org/3/library/typing.html#typing.Literal)[‘info’, ‘warn’]

### artful.shot_schedule.SHOT_SCHEDULE_TIER *= 'shot-schedule'*

Default lacing tier for persisted schedules — so several schedules over
one asset (a draft and a revision, say) stay distinguishable by tier.

### *class* artful.shot_schedule.ShotEntry(\*, shot_id, panel_id=None, beat_id=None, description='', characters=<factory>, shot_size=None, angle=None, movement=None, duration_seconds_estimate=None, duration_source=None, max_duration_seconds=None, max_characters_in_frame=None, aspect=None, resolution=None, allow_last_frame_anchor=False, has_dialogue=False, has_action=False, take_budget=None, clump_id=None, risk_flags=<factory>, notes='')

Bases: `BaseModel`

One row of a shot schedule: what to shoot, and what bounds it.

Position in `ShotScheduleBody.shots` **is** the shot’s order —
there is deliberately no `order` field to disagree with it.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### *class* artful.shot_schedule.ShotScheduleBody(\*, schedule_id, title='', model_id=None, advised_for_model_id=None, aspect='16:9', resolution=None, shots=<factory>, risk_flags=<factory>, notes='')

Bases: `BaseModel`

The body of a shot-schedule annotation — the ordered shot list.

The annotation’s `reference` carries the `asset_id` this schedule
plans, so it is not duplicated here (same split as
[`artful.PanelBody`](_autosummary/artful.html.md#artful.PanelBody)).

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

#### *property* needs_advice *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

True when the risk flags do not (or no longer) match `model_id`.

A schedule with no `model_id` cannot be advised, so it never
*needs* advice; one whose model changed since it was advised always
does.

#### shot(shot_id)

The entry with `shot_id`, or None. Mirrors `Storyboard.panel`.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ShotEntry`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotEntry)]

### artful.shot_schedule.load_shot_schedule(store, `*`, asset_id, schedule_id=None, tier='shot-schedule')

One schedule, or None when there is no match.

Saves append (see [`save_shot_schedule()`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.save_shot_schedule)), so a store can hold
several revisions of one schedule. This returns the **latest** match:
the last one in store order. With `schedule_id` given, the latest
revision of that schedule; without it, the latest schedule for
`asset_id` / `tier` — convenient for the one-schedule-per-asset
case. Use [`load_shot_schedules()`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.load_shot_schedules) to see every revision.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ShotScheduleBody`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotScheduleBody)]

### artful.shot_schedule.load_shot_schedules(store, `*`, asset_id, tier='shot-schedule')

Every schedule in `store` for `asset_id` / `tier`, in store order.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`ShotScheduleBody`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotScheduleBody)]

### artful.shot_schedule.new_schedule_id(prefix='sch')

Generate a fresh short schedule id (e.g. `"sch3f7c1"`).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### artful.shot_schedule.new_shot_id(prefix='sh')

Generate a fresh short shot id (e.g. `"sh3f7c1"`).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### artful.shot_schedule.save_shot_schedule(schedule, store, `*`, asset_id, tier='shot-schedule', was_attributed_to='user:unknown', was_generated_by='agent:artful')

Persist `schedule` into `store` as one timeless annotation.

Like [`artful.save_storyboard()`](_autosummary/artful.html.md#artful.save_storyboard) this *appends* — saving twice adds
a second annotation rather than replacing the first, so a store can
hold a schedule’s revision history. Use `tier` (or `schedule_id`)
to tell revisions apart on load.

* **Parameters:**
  * **schedule** ([`ShotScheduleBody`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotScheduleBody)) – The [`ShotScheduleBody`](_autosummary/artful.shot_schedule.html.md#artful.shot_schedule.ShotScheduleBody) to persist.
  * **store** (`IntervalAnnotationStore`) – Any `lacing.IntervalAnnotationStore`.
  * **asset_id** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The asset this schedule plans (goes on the annotation’s
    `reference`, not into the body).
  * **tier** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Tier name for the persisted annotation.
  * **was_generated_by** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Provenance fields.
* **Return type:**
  `Annotation`
* **Returns:**
  The persisted `lacing.Annotation`.


# _autosummary/artful.store.html.md

# artful.store

Round-trip a `Storyboard` through a lacing store.

Persistence model:

- Each `PanelBody` is stored as a `lacing.Annotation` whose
  `body` is the panel body, `body_schema_uri` is
  `PANEL_BODY_SCHEMA_URI`, `reference` is a `lacing.MediaRef`
  > (asset_id of the timeline + the panel’s interval), and `tier` is the
  > storyboard title (or “storyboard” by default).
- The storyboard’s `style` and `aspect` (no per-panel interval) are
  stored as one *timeless* annotation tagged with the same tier name and a
  small distinct body schema URI.

This way every adapter lacing already supports (TextGrid, EAF, JAMS, OTIO,
WebVTT, Web Annotation, JAMS, Label Studio, …) can round-trip a storyboard
unchanged. Apps add storyboard semantics by reading panels via
[`load_storyboard()`](_autosummary/artful.store.html.md#artful.store.load_storyboard); the underlying lacing store stays the single SSOT.

### Functions

| [`load_storyboard`](_autosummary/artful.store.html.md#artful.store.load_storyboard)(store, \*, asset_id[, tier])       | Read panels from `store` and reconstruct a `Storyboard`.                                                            |
|-----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------|
| [`make_prov`](_autosummary/artful.store.html.md#artful.store.make_prov)(was_generated_by, was_attributed_to)     | Build the create-activity `lacing.Provenance` artful stamps on every annotation it persists.                        |
| [`panel_intervals_from_panels`](_autosummary/artful.store.html.md#artful.store.panel_intervals_from_panels)(panels)                | Convenience: build the panel_intervals dict for [`save_storyboard()`](_autosummary/artful.store.html.md#artful.store.save_storyboard). |
| [`save_storyboard`](_autosummary/artful.store.html.md#artful.store.save_storyboard)(storyboard, store, \*, ...[, ...]) | Persist `storyboard` into `store`.                                                                                  |

### Classes

| [`StoryboardMetaBody`](_autosummary/artful.store.html.md#artful.store.StoryboardMetaBody)(\*[, title, style, aspect])   | Body of the annotation that stores a storyboard's title, style and aspect.   |
|---------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------|

### *class* artful.store.StoryboardMetaBody(`*`, title='', style='', aspect='16:9')

Bases: `BaseModel`

Body of the annotation that stores a storyboard’s title, style and aspect.

#### model_config *: [ClassVar](https://docs.python.org/3/library/typing.html#typing.ClassVar)[ConfigDict]* *= {'extra': 'forbid', 'frozen': True}*

Configuration for the model, should be a dictionary conforming to [`ConfigDict`][pydantic.config.ConfigDict].

### artful.store.load_storyboard(store, `*`, asset_id, tier='storyboard')

Read panels from `store` and reconstruct a `Storyboard`.

Filters by `tier` (default `"storyboard"`) and `asset_id` (so a
store holding multiple storyboards over multiple assets stays clean).
Panels are returned ordered by interval start.

* **Return type:**
  [`Storyboard`](_autosummary/artful.schema.html.md#artful.schema.Storyboard)

### artful.store.make_prov(was_generated_by, was_attributed_to)

Build the create-activity `lacing.Provenance` artful stamps on
every annotation it persists. Package-internal (not in `artful.__all__`);
shared by [`artful.store`](_autosummary/artful.store.html.md#module-artful.store) and [`artful.shot_schedule`](_autosummary/artful.shot_schedule.html.md#module-artful.shot_schedule).

* **Return type:**
  `Provenance`

### artful.store.panel_intervals_from_panels(panels)

Convenience: build the panel_intervals dict for [`save_storyboard()`](_autosummary/artful.store.html.md#artful.store.save_storyboard).

Takes an iterable of `(panel_id, start_s, end_s)` triples. Returns a
dict keyed by panel_id with TimeInterval values.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), `TimeInterval`]

### artful.store.save_storyboard(storyboard, store, `*`, panel_intervals, tier='storyboard', was_attributed_to='user:unknown', was_generated_by='agent:artful')

Persist `storyboard` into `store`.

* **Parameters:**
  * **storyboard** ([`Storyboard`](_autosummary/artful.schema.html.md#artful.schema.Storyboard)) – The `Storyboard` to persist.
  * **store** (`IntervalAnnotationStore`) – A lacing store (any `IntervalAnnotationStore`).
  * **panel_intervals** ([`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), `TimeInterval`]) – Per-panel-id mapping to a `lacing.TimeInterval`.
    Required because `PanelBody` itself does not carry the
    interval (it lives on the annotation’s reference); the caller must
    tell us which time span each panel covers.
  * **tier** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Tier name for the persisted annotations. Defaults to
    `"storyboard"` so multiple storyboards over the same asset can
    be distinguished by tier.
  * **was_generated_by** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Provenance fields applied to
    every persisted annotation.
* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[`Annotation`]
* **Returns:**
  The list of persisted `Annotation` instances (panels, then meta).


# ai-agents.html.md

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


# about-this-build.html.md

# About this build

This documentation was built on **2026-12-24 05:08 UTC** from commit d69aaf5 on branch main, for **artful 0.0.23** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | d69aaf54f4d3573219b153b22a5d2070c4692083 |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/reeleehq/artful       |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | reeleehq/artful                                                               |
| Run          | 51514784490                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | d69aaf54f4d3573219b153b22a5d2070c4692083 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                           |
|---------------|---------------------------|
| theme         | auto (Sphinx theme furo)  |
| accent        | #5e4698                   |
| api_generator | autosummary               |
| ignore        | tests/, scrap/, examples/ |
| agent_outputs | true                      |
| aggregates    | md                        |
| ai_artifacts  | true                      |

## Package on PyPI

Latest release: 0.0.23, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/reeleehq/artful && cd artful
git checkout d69aaf54f4d3573219b153b22a5d2070c4692083
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).


