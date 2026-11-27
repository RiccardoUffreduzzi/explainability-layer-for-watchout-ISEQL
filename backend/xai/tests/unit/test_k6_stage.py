"""``K6Stage``: Report 2 in its own folder, read from K4, independent of Report 1."""

import logging
from pathlib import Path
from types import SimpleNamespace

import pytest

from xai.contract import ContractDraft
from xai.contract.report import load_report, load_trace
from xai.k1_harvester.output import AnalysisFolder
from xai.k2.stage import K2Stage
from xai.k4_planner.stage import K4Stage
from xai.k5_report1.stage import K5Stage
from xai.k6_report2.stage import K6Stage
from xai.pipeline.paths import K6_FOLDER, k2_path, k4_path, k5_path, k6_path
from xai.pipeline.runner import ReportPipeline, ReportStage
from xai.reporting.failure import ReportFailure
from xai.reporting.files import ReportFiles, write_report
from xai.reporting.ports import LlmUnavailable
from xai.tests import k5_support
from xai.tests.k5_support import EchoModel, ScriptedModel, StillFrames
from xai.tests.k6_support import PlainEchoModel, hand_text, writer
from xai.tests.support import EXAMPLES_DIR, from_json_data, load_example

ANALYSIS = "an_test"
HANDOFF = "handoff_s21_A"
EV = "ev_beffcb6f2a6e"


def _draft(name: str) -> ContractDraft:
    return from_json_data(ContractDraft, load_example(EXAMPLES_DIR / f"{name}.bozza.json"))


def _planned(root: Path, name: str = HANDOFF) -> tuple[ContractDraft, Path]:
    """The draft through K2 and K4, as the pipeline leaves it before K5 and K6."""
    draft = _draft(name)
    draft_path = AnalysisFolder(root, ANALYSIS).draft_path(draft.event.label, draft.event.event_id)
    K2Stage().process(draft, draft_path)
    K4Stage().process(draft, draft_path)
    return draft, draft_path


def test_the_stage_reads_k4_and_satisfies_the_protocol() -> None:
    stage: ReportStage = K6Stage(writer(PlainEchoModel()))

    assert (stage.name, K6Stage.reads_from) == ("k6", "k4")


def test_the_report_goes_in_the_k6_folder() -> None:
    draft_path = Path("out") / ANALYSIS / "handoff" / f"{EV}.json"

    assert K6_FOLDER == "k6"
    assert k6_path(draft_path) == Path("out") / ANALYSIS / "k6" / "handoff" / f"{EV}.json"


def test_a_writer_of_report_1_is_refused() -> None:
    with pytest.raises(ValueError, match="Report 2"):
        K6Stage(k5_support.writer(EchoModel()))


def test_report_2_is_written_in_its_own_folder(tmp_path: Path) -> None:
    draft, draft_path = _planned(tmp_path)

    K6Stage(writer(ScriptedModel([hand_text(HANDOFF)]), frames=StillFrames())).process(draft, draft_path)

    files = ReportFiles.of(k6_path(draft_path))
    assert files.json == tmp_path / ANALYSIS / "k6" / "handoff" / f"{EV}.json"
    assert files.markdown.name == f"{EV}.md" and files.trace.name == f"{EV}.trace.json"
    assert files.image.name == f"{EV}.jpg" and files.image.exists()
    report = load_report(files.json.read_text(encoding="utf-8"))
    assert (report.report_meta.event_id, report.report_meta.report) == (EV, 2)
    assert load_trace(files.trace.read_text(encoding="utf-8")).calls[0].answer == hand_text(HANDOFF)
    assert not list(files.json.parent.glob("*.tmp"))


def test_the_files_of_the_other_stages_are_left_alone(tmp_path: Path) -> None:
    draft, draft_path = _planned(tmp_path)
    before = {p: p.read_bytes() for p in (tmp_path / ANALYSIS).rglob("*") if p.is_file()}

    K6Stage(writer(PlainEchoModel())).process(draft, draft_path)

    assert all(p.read_bytes() == data for p, data in before.items())
    assert not k5_path(draft_path).exists()


def test_an_up_to_date_report_does_not_call_the_llm_again(tmp_path: Path) -> None:
    _, draft_path = _planned(tmp_path)
    target = k6_path(draft_path)
    write_report(
        writer(ScriptedModel([hand_text(HANDOFF)])), k4_path(draft_path), k2_path(draft_path), target
    )
    silent = ScriptedModel([])

    status = write_report(writer(silent), k4_path(draft_path), k2_path(draft_path), target)

    assert (status, silent.prompts) == ("current", [])


def test_force_writes_an_up_to_date_report_again(tmp_path: Path) -> None:
    draft, draft_path = _planned(tmp_path)
    llm = ScriptedModel([hand_text(HANDOFF), hand_text(HANDOFF)])
    K6Stage(writer(llm)).process(draft, draft_path)

    K6Stage(writer(llm), force=True).process(draft, draft_path)

    assert len(llm.prompts) == 2


def test_without_plan_there_is_no_report(tmp_path: Path) -> None:
    draft = _draft(HANDOFF)
    draft_path = AnalysisFolder(tmp_path, ANALYSIS).draft_path("handoff", EV)

    with pytest.raises(ReportFailure) as caught:
        K6Stage(writer(PlainEchoModel())).process(draft, draft_path)

    assert caught.value.code == "PLAN_NOT_FOUND"
    assert not k6_path(draft_path).exists()


def test_a_failed_report_1_does_not_stop_report_2(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    draft = _draft(HANDOFF)
    outcome = SimpleNamespace(drafts=lambda: [(1, SimpleNamespace(draft=draft, event_id=EV))])
    stages = (
        K2Stage(),
        K4Stage(),
        K5Stage(k5_support.writer(ScriptedModel([LlmUnavailable("down")]))),
        K6Stage(writer(ScriptedModel([hand_text(HANDOFF)]))),
    )
    pipeline = ReportPipeline(harvester=None, stages=stages)  # type: ignore[arg-type]

    with caplog.at_level(logging.ERROR, logger="xai.pipeline"):
        pipeline._later_stages(outcome, AnalysisFolder(tmp_path, ANALYSIS))  # type: ignore[arg-type]

    assert "stage k5 failed" in caplog.text
    assert (tmp_path / ANALYSIS / "k6" / "handoff" / f"{EV}.json").exists()
    assert not (tmp_path / ANALYSIS / "k5" / "handoff" / f"{EV}.json").exists()


def test_a_failed_k4_stops_report_2(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    class _NoPlan:
        name = "k4"
        reads_from = "k2"

        def process(self, draft: ContractDraft, draft_path: Path) -> None:
            raise RuntimeError("no plan")

    draft = _draft(HANDOFF)
    outcome = SimpleNamespace(drafts=lambda: [(1, SimpleNamespace(draft=draft, event_id=EV))])
    echo = PlainEchoModel()
    pipeline = ReportPipeline(
        harvester=None,  # type: ignore[arg-type]
        stages=(K2Stage(), _NoPlan(), K6Stage(writer(echo))),
    )

    pipeline._later_stages(outcome, AnalysisFolder(tmp_path, ANALYSIS))  # type: ignore[arg-type]

    assert echo.prompts == []
    assert "stage k6 skipped" in caplog.text
