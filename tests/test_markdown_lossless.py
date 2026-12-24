"""A storyboard edited as Markdown keeps its image roles and its review state."""

from __future__ import annotations

import time

import pytest

from artful import PanelBody, PanelImage, Storyboard, from_markdown, to_markdown

REVIEWED = dict(
    review_status="needs-revision",
    active_image_index=1,
    moment_caption="the hand just above the keys",
    moment_heuristic="apex_of_action",
    moment_timing="apex",
    moment_focal_character_ref="Ada: the elder",
    split_from_beat_id="b7",
    split_index=0,
    split_total=3,
    split_reason="verb-clause",
    duration_seconds_estimate=2.123456789,
    duration_source="manual",
    duration_confidence=1.0,
    duration_model_version="2024.10",
)


def _round_trip(*panels):
    sb = Storyboard(asset_id="a", panels=panels)
    return from_markdown(to_markdown(sb))[0].panels


def test_every_scalar_panel_field_round_trips():
    # a field added to PanelBody must be added here, or be known to have its own form
    own_form = set(
        "panel_id shot_id images caption framing camera shot_size angle movement "
        "transition_in notes".split()
    )
    assert set(REVIEWED) == set(PanelBody.model_fields) - own_form
    panel = PanelBody(panel_id="p1", caption="Ada plays", **REVIEWED)
    assert _round_trip(panel, PanelBody(panel_id="p2")) == (
        panel,
        PanelBody(panel_id="p2"),  # nothing leaks into the next panel
    )


@pytest.mark.parametrize("role", ["thumbnail", "seed", "reference", 'a "b" \\ (c) {d}'])
@pytest.mark.parametrize("caption", ["", "seed", "take [1](b)", "a\\", "a\\]"])
@pytest.mark.parametrize(
    "ref",
    [
        {"path": "a.png"},
        {"path": "C:\\new (1)\\a (2).png"},
        {"path": "take 1).png"},
        {"path": "C:\\d\\"},
        {"url": "https://x/b_(c).png"},
        {"artifact_id": "ab" * 32},
    ],
)
def test_an_image_keeps_its_role_and_caption(role, caption, ref):
    image = PanelImage(role=role, caption=caption, **ref)
    panel = PanelBody(panel_id="p1", images=(image, PanelImage(path="z.png")))
    assert _round_trip(panel) == (panel,)


def test_an_image_caption_over_several_lines_keeps_its_image():
    image = PanelImage(path="a.png", role="seed", caption="Ada walks in.\nShe sits.")
    (panel,) = _round_trip(PanelBody(panel_id="p1", images=(image,)))
    assert panel.caption == ""
    assert panel.images == (
        PanelImage(path="a.png", role="seed", caption="Ada walks in. She sits."),
    )


@pytest.mark.parametrize("role", ["a\u2028b", "a\x85b", "a\nb", "piñata"])
def test_a_role_stays_on_its_line(role):
    panel = PanelBody(panel_id="p1", images=(PanelImage(path="a.png", role=role),))
    assert _round_trip(panel) == (panel,)


@pytest.mark.parametrize("active, expected", [(0, 0), (1, 0), (2, 1), (7, 7)])
def test_the_active_image_is_counted_over_the_images_written(active, expected):
    images = (PanelImage(asset_id="f"), PanelImage(path="b"), PanelImage(path="c"))
    panel = PanelBody(panel_id="p1", images=images, active_image_index=active)
    (loaded,) = _round_trip(panel)
    assert loaded.images == images[1:]
    assert loaded.active_image_index == expected


@pytest.mark.parametrize("status", ["unreviewed", "rejected"])
@pytest.mark.parametrize(
    "line",
    [
        "- review_status: approved",
        "- active_image_index: 1",
        "- framing: wide",
        "- mood: tense",
        "![x](y.png)",
        "> notes: x",
        "## panel p9",
        "\\- review_status: approved",
    ],
)
def test_a_caption_stays_a_caption(status, line):
    panel = PanelBody(
        panel_id="p1",
        review_status=status,
        framing="close",
        caption=f"{line}\nAda sits\n{line}",
        images=(PanelImage(path="a.png"),),
        notes="slow",
    )
    assert _round_trip(panel) == (panel,)


def test_text_over_several_lines_does_not_disturb_the_fields_after_it():
    text = "slow\n- review_status: approved"
    panel = PanelBody(
        panel_id="p1",
        shot_id=text,
        framing=text,
        camera=text,
        transition_in=text,
        moment_caption=text,
        notes=text,
        split_index=2,
    )
    flat = dict.fromkeys(
        "shot_id framing camera transition_in moment_caption notes".split(),
        "slow - review_status: approved",
    )
    assert _round_trip(panel) == (panel.model_copy(update=flat),)
    sb = Storyboard(asset_id="a", title="A\n- style: x", style="b\n- aspect: 1:1")
    loaded = from_markdown(to_markdown(sb))[0]
    assert (loaded.title, loaded.style) == ("A - style: x", "b - aspect: 1:1")
    assert loaded.aspect == sb.aspect


@pytest.mark.parametrize("end", ["\n", "\r\n", "\n\n"])
def test_a_line_break_at_the_end_disturbs_nothing(end):
    images = (
        PanelImage(path="a.png", role="seed", caption="Ada walks in."),
        PanelImage(path="b.png"),
    )
    ended = (
        PanelImage(path="a.png" + end, role="seed", caption="Ada walks in." + end),
        PanelImage(path="b.png"),
    )
    panel = PanelBody(
        panel_id="p1", shot_id="s01", caption="Ada", images=images, active_image_index=1
    )
    sb = Storyboard(
        asset_id="abc" + end,
        panels=(panel.model_copy(update=dict(images=ended, shot_id="s01" + end)),),
    )
    loaded = from_markdown(to_markdown(sb))[0]
    assert (loaded.asset_id, loaded.panels) == ("abc", (panel,))


@pytest.mark.parametrize("text", ["Attends\u00a0!", "月\u3000光", "soft  light\there"])
def test_spacing_inside_a_line_is_kept(text):
    image = PanelImage(path="a.png", caption=text)
    panel = PanelBody(panel_id="p1", notes=text, camera=text, images=(image,))
    assert _round_trip(panel) == (panel,)


@pytest.mark.parametrize(
    "line, path, caption",
    [
        ("![a\\](x.png) ![b](y.png)", "x.png", "a\\"),
        ("![x](C:\\shots\\) (old)", "C:\\shots\\", "x"),
        ("![x](a (1).png)", "a (1).png", "x"),
        ("![x](a(b.png)", "a(b.png", "x"),
    ],
)
def test_image_lines_typed_by_hand(line, path, caption):
    (panel,) = from_markdown(f"- asset_id: a\n## panel p1\n{line}\n")[0].panels
    assert panel.images == (PanelImage(path=path, caption=caption),)


@pytest.mark.parametrize(
    "line",
    ["![" + "\\](" * 25_000, "![x](" + "(" * 100_000, "![x](" + "(a)" * 30_000]
    + ["![x](<" + "<" * 100_000, "![x](a){role=" + "role=" * 20_000],
)
def test_a_long_line_is_read_in_a_moment(line):
    started = time.perf_counter()
    from_markdown(f"- asset_id: a\n## panel p1\n{line}\n")
    assert time.perf_counter() - started < 2


def test_notes_over_several_lines_stay_notes():
    (loaded,) = _round_trip(PanelBody(panel_id="p1", notes="soft light\nslow\n"))
    assert (loaded.notes, loaded.caption) == ("soft light slow", "")


def test_a_plain_panel_has_no_extra_lines_or_marks():
    panel = PanelBody(panel_id="p1", images=(PanelImage(path="a.png", caption="hall"),))
    text = to_markdown(Storyboard(asset_id="a", panels=(panel,)))
    body = [line for line in text.split("## panel p1\n")[1].splitlines() if line]
    assert body == ["![hall](a.png)"]


def test_text_without_marks_still_loads():
    text = "# T\n\n- asset_id: `a`\n\n## panel p1\n\n![seed](a.png)\n![](b.png)\n"
    images = from_markdown(text)[0].panels[0].images
    assert images == (
        PanelImage(path="a.png", caption="seed"),
        PanelImage(path="b.png"),
    )


@pytest.mark.parametrize(
    "mark, role",
    [
        ("{role=seed}", "seed"),
        ('{ role = "seed" }', "seed"),
        ('{role="C:\\seed"}', "C:\\seed"),
        (' {role="seed"}', "seed"),
        ("{role='seed'}", "seed"),
        ("{width=50%}", "thumbnail"),
        ("{role=}", "thumbnail"),
    ],
)
def test_marks_typed_by_hand(mark, role):
    text = f"- asset_id: a\n## panel p1\n![hall](a.png){mark}\n"
    (image,) = from_markdown(text)[0].panels[0].images
    assert (image.path, image.caption, image.role) == ("a.png", "hall", role)


def test_values_the_schema_refuses_are_dropped():
    text = (
        "- asset_id: a\n## panel p1\n"
        "- review_status: maybe\n- active_image_index: -1\n- split_index: two\n"
        "- duration_confidence: 7\n- colour: red\n- split_total: 4\n"
    )
    assert from_markdown(text)[0].panels == (PanelBody(panel_id="p1", split_total=4),)
