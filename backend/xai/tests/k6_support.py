"""Plans, inputs, LLMs and expected files shared by the tests of Report 2 (K6).

The texts the LLM would write are written by hand in ``tests/data/k6/text/<name>.txt`` for the
golden plans of K4; the expected inputs, prompts and reports are in ``tests/data/k6/``. The
plans, the scripted LLMs and the frames are those of K5 (``xai.tests.k5_support``).
"""

import json
from pathlib import Path
from typing import Any

from xai.adapters.report_resources import load_prompt, load_sentences
from xai.contract.report import LlmSettings
from xai.k6_report2.profile import REPORT2
from xai.reporting.llm_input import ReportInput, build_input
from xai.reporting.ports import FrameImages, LanguageModel
from xai.reporting.writer import ReportWriter
from xai.tests.k4_plan_support import source_and_plan
from xai.tests.k4_support import Change
from xai.tests.k5_support import LABELS, PLACEHOLDER, SECTION_LINE, EchoModel
from xai.tests.support import EXAMPLES_DIR

K6_DATA_DIR = EXAMPLES_DIR / "k6"
TEXT_DIR = K6_DATA_DIR / "text"
INPUT_DIR = K6_DATA_DIR / "input"
PROMPT_DIR = K6_DATA_DIR / "prompt"
REPORT_DIR = K6_DATA_DIR / "report"


def hand_text(name: str) -> str:
    """The text written by hand for the golden plan ``name``, as an LLM would answer Report 2."""
    return (TEXT_DIR / f"{name}.txt").read_text(encoding="utf-8")


def input_of(name: str, change: Change | None = None) -> ReportInput:
    document, plan = source_and_plan(name, change)
    return build_input(plan, document, REPORT2, LABELS)


def writer(llm: LanguageModel, max_attempts: int = 3, frames: FrameImages | None = None) -> ReportWriter:
    return ReportWriter(
        REPORT2,
        load_prompt("report2"),
        load_sentences("report2"),
        llm,
        LABELS,
        max_attempts=max_attempts,
        frames=frames,
    )


class PlainEchoModel(EchoModel):
    """Writes one plain sentence per step of Report 2, as the smallest text that can be rendered.

    A step with a sentence of the system cites it; the key frame says its time; any other step
    says its glossary phrase, with each placeholder replaced by a neutral word.
    """

    @property
    def settings(self) -> LlmSettings:
        return LlmSettings(provider="test", model="plain-echo", temperature=0.0, seed=None)

    @staticmethod
    def _sentence(step: str, data: dict[str, Any]) -> str:
        values = data["values"]
        if f"{step}.fixed_text" in values:
            return f"{{{step}.fixed_text}} [{step}]"
        entry = next(s for s in data["plan"]["steps"] if s["step_id"] == step)
        if entry["type"] == "context":
            key_frame = next(name.split(".")[0] for name in values if name.endswith(".at"))
            return f"The key moment of this detection is at {{{key_frame}.at}}. [{step}]"
        term = entry.get("term")
        if term is None:
            return f"This is part of what the system saw. [{step}]"
        phrase = PLACEHOLDER.sub("it", data["glossary"][term]["phrase"])
        return f"The system noted this: {phrase}. [{step}]"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def sections_of(prompt: str) -> list[tuple[str, list[str]]]:
    """The ``(title, step IDs)`` the prompt asks the LLM to write."""
    return [(title, steps.split(", ")) for title, steps in SECTION_LINE.findall(prompt)]


def prompt_input(prompt: str) -> dict[str, Any]:
    """The JSON object at the end of a prompt."""
    data: dict[str, Any] = json.loads(prompt.rpartition("# Input")[2])
    return data
