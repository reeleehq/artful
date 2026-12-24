"""A storyboard edited as Markdown keeps its image roles and its review state."""

from __future__ import annotations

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
@pytest.mark.parametrize("caption", ["", "seed", "the hall"])
@pytest.mark.parametrize(
    "ref",
    [{"path": "a.png"}, {"url": "https://x/b.png"}, {"artifact_id": "ab" * 32}],
)
def test_an_image_keeps_its_role_and_caption(role, caption, ref):
    image = PanelImage(role=role, caption=caption, **ref)
    panel = PanelBody(panel_id="p1", images=(image, PanelImage(path="z.png")))
    assert _round_trip(panel) == (panel,)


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
