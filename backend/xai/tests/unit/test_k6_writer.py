"""``ReportWriter`` with the profile of Report 2: valid reports, plain language, the sentence of K2."""

import pytest

from xai.contract.report import dump_report
from xai.reporting.failure import ReportFailure
from xai.tests.k4_support import GOLDEN_NAMES
from xai.tests.k5_support import ScriptedModel, StillFrames, pair_of
from xai.tests.k6_support import PlainEchoModel, hand_text, writer

HANDOFF = "handoff_s21_A"
AUDIO = "vehicle_collision_s15_C_audio"
REINFORCEMENT = "The event was detected by both video and audio, in the same time interval."
"""The sentence of K2: it is not written by the LLM, so the check of the words leaves it out."""
RULE_WORDS = (
    "rule",
    "selection",
    "operator",
    "predicate",
    "interval",
    "frame",
    "row",
    "variable",
    "condition",
)
"""Words of the rule language: the text for the client must not use them."""


@pytest.mark.parametrize("name", GOLDEN_NAMES)
def test_the_hand_written_text_makes_a_valid_report(name: str) -> None:
    written = writer(ScriptedModel([hand_text(name)]), frames=StillFrames()).write(*pair_of(name))

    assert written.report.report_meta.attempts == 1
    assert written.report.report_meta.report == 2


@pytest.mark.parametrize("name", GOLDEN_NAMES)
def test_a_plain_text_makes_a_valid_report_on_any_plan(name: str) -> None:
    written = writer(PlainEchoModel(), frames=StillFrames()).write(*pair_of(name))

    assert written.report.sections[0].title == "What happened"


@pytest.mark.parametrize("name", GOLDEN_NAMES)
def test_the_report_has_no_word_of_the_rule_language(name: str) -> None:
    written = writer(ScriptedModel([hand_text(name)]), frames=StillFrames()).write(*pair_of(name))
    text = "\n".join(line for line in written.markdown.splitlines() if not line.startswith("!["))
    text = text.replace(REINFORCEMENT, "")
    words = text.lower().replace(".", " ").replace(",", " ").split()

    assert not [w for w in RULE_WORDS if w in words]
    assert "limits" not in text.lower() and "provenance" not in text.lower()


def test_the_sentence_of_the_reinforcement_is_the_one_of_k2() -> None:
    written = writer(ScriptedModel([hand_text(AUDIO)])).write(*pair_of(AUDIO))

    assert REINFORCEMENT in written.markdown
    assert [s.title for s in written.report.sections] == ["What happened", "Video and audio"]


def test_the_key_frame_is_shown_with_its_caption_after_what_happened() -> None:
    frames = StillFrames()

    written = writer(ScriptedModel([hand_text(HANDOFF)]), frames=frames).write(*pair_of(HANDOFF))

    figure = written.report.sections[0].figure
    assert figure is not None and figure.status == "shown"
    assert figure.caption == "The moment the system picked, at 0:04.5."
    assert written.image == frames.jpeg
    assert len(frames.asked) == 1


def test_a_missing_picture_is_said_in_one_plain_sentence() -> None:
    written = writer(ScriptedModel([hand_text(HANDOFF)]), frames=StillFrames(missing="no video")).write(
        *pair_of(HANDOFF)
    )

    figure = written.report.sections[0].figure
    assert figure is not None and figure.status == "not_available"
    assert figure.caption == "The picture of this moment is not available."
    assert written.image is None


def test_without_frames_there_is_no_figure() -> None:
    written = writer(ScriptedModel([hand_text(HANDOFF)])).write(*pair_of(HANDOFF))

    assert written.report.sections[0].figure is None


def test_a_wrong_title_goes_back_and_the_second_answer_is_used() -> None:
    wrong = hand_text(HANDOFF).replace("## What happened", "## Summary")
    llm = ScriptedModel([wrong, hand_text(HANDOFF)])

    written = writer(llm).write(*pair_of(HANDOFF))

    assert written.report.report_meta.attempts == 2
    assert [bool(c.problems) for c in written.trace.calls] == [True, False]


def test_three_wrong_answers_give_no_report() -> None:
    llm = ScriptedModel(["No sections here."] * 3)

    with pytest.raises(ReportFailure) as caught:
        writer(llm, max_attempts=3).write(*pair_of(HANDOFF))

    assert caught.value.code == "TEXT_NOT_RENDERABLE"
    assert len(llm.prompts) == 3


def test_the_same_text_gives_the_same_report() -> None:
    first = writer(ScriptedModel([hand_text(HANDOFF)])).write(*pair_of(HANDOFF))
    second = writer(ScriptedModel([hand_text(HANDOFF)])).write(*pair_of(HANDOFF))

    assert dump_report(first.report) == dump_report(second.report)
    assert first.markdown == second.markdown
