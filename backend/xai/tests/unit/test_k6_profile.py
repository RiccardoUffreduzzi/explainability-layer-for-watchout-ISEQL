"""The profile of Report 2: what the LLM receives and writes for the final client."""

import re

import pytest

from xai.contract.plan import StepType
from xai.k6_report2.profile import REPORT2, VIDEO_AND_AUDIO, WHAT_HAPPENED
from xai.tests.k4_support import GOLDEN_NAMES
from xai.tests.k5_support import ScriptedModel
from xai.tests.k6_support import input_of, prompt_input, sections_of, writer
from xai.tests.support import XAI_DIR

AUDIO = "vehicle_collision_s15_C_audio"
HANDOFF = "handoff_s21_A"


def _prompt(name: str) -> str:
    return writer(ScriptedModel([])).prompt_of(input_of(name))


def test_the_profile_is_report_2_and_reads_only_the_steps_for_the_client() -> None:
    assert (REPORT2.number, REPORT2.name, REPORT2.only_in_report2) == (2, "report2", True)
    assert REPORT2.cites_rule_definition is False
    assert REPORT2.figure_section == WHAT_HAPPENED
    assert [s.title for s in REPORT2.sections] == [WHAT_HAPPENED, VIDEO_AND_AUDIO]
    assert not any(s.by_system for s in REPORT2.sections)


def test_the_profile_has_no_section_for_the_rule_the_limits_or_the_provenance() -> None:
    covered = {t for s in REPORT2.sections for t in s.step_types}

    assert covered == {StepType.OBSERVATION, StepType.CONCLUSION, StepType.CONTEXT, StepType.REINFORCEMENT}


@pytest.mark.parametrize("name", GOLDEN_NAMES)
def test_the_llm_receives_only_steps_in_report_2(name: str) -> None:
    steps = input_of(name).steps

    assert steps and all(step.in_report2 for step in steps)
    assert not any(step.step_id.startswith(("s_lim_", "s_prov_")) for step in steps)
    assert not {"s_s1_op1", "s_s1_cc1", "s_s1_cc2"} & {step.step_id for step in steps}


@pytest.mark.parametrize("name", GOLDEN_NAMES)
def test_the_llm_writes_every_section_and_the_system_none(name: str) -> None:
    prompt = _prompt(name)
    asked = sections_of(prompt)

    assert asked[0][0] == WHAT_HAPPENED
    assert {step for _, steps in asked for step in steps} == {s.step_id for s in input_of(name).steps}


def test_the_second_section_exists_only_with_a_reinforcement() -> None:
    assert [t for t, _ in sections_of(_prompt(HANDOFF))] == [WHAT_HAPPENED]
    assert [t for t, _ in sections_of(_prompt(AUDIO))] == [WHAT_HAPPENED, VIDEO_AND_AUDIO]


def test_the_prompt_has_its_slots_filled_and_the_input_at_the_end() -> None:
    prompt = _prompt(HANDOFF)

    assert "{{" not in prompt
    assert prompt_input(prompt)["plan"]["plan_meta"]["event_id"] == "ev_beffcb6f2a6e"


def test_the_prompt_names_no_event() -> None:
    template = (XAI_DIR / "resources" / "prompts" / "report2.txt").read_text(encoding="utf-8")

    assert not re.search(r"\b(fight|handoff|gunshot|collision|suspicious)\b", template, re.IGNORECASE)


def test_the_system_sentences_of_report_2_are_only_the_caption_of_the_key_frame() -> None:
    from xai.adapters.report_resources import load_sentences

    sentences = load_sentences("report2")

    assert (sentences.steps, sentences.bindings, sentences.intervals, sentences.limits) == ({}, {}, {}, {})
    assert set(sentences.figure) == {"shown", "shown_without_time", "not_available"}
