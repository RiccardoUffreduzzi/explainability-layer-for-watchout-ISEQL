"""``python -m xai.cli.reports --report 2`` and K6 in the pipeline of ``python -m xai.cli.pipeline``."""

from pathlib import Path

import pytest

from xai.cli import pipeline as pipeline_cli
from xai.cli import reports
from xai.contract import ContractDraft
from xai.contract.report import load_report
from xai.k1_harvester.output import AnalysisFolder
from xai.k2.stage import K2Stage
from xai.k4_planner.stage import K4Stage
from xai.k5_report1.stage import K5Stage
from xai.k6_report2.stage import K6Stage
from xai.pipeline.paths import k4_path, k5_path, k6_path
from xai.reporting.catalogue import ReportConfig
from xai.tests.k5_support import ScriptedModel
from xai.tests.k6_support import PlainEchoModel, hand_text
from xai.tests.support import EXAMPLES_DIR, from_json_data, load_example

ANALYSIS = "an_test"
HANDOFF = "handoff_s21_A"


def _planned(out: Path, name: str) -> Path:
    """The plan of the example draft ``name`` under ``out``, with its source of truth."""
    draft = from_json_data(ContractDraft, load_example(EXAMPLES_DIR / f"{name}.bozza.json"))
    draft_path = AnalysisFolder(out, ANALYSIS).draft_path(draft.event.label, draft.event.event_id)
    K2Stage().process(draft, draft_path)
    K4Stage().process(draft, draft_path)
    return draft_path


def _use(monkeypatch: pytest.MonkeyPatch, llm: object) -> None:
    monkeypatch.setattr(reports, "configured_llm", lambda config: llm)


def test_write_report_2_writes_in_the_k6_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    draft_path = _planned(tmp_path, HANDOFF)
    _use(monkeypatch, ScriptedModel([hand_text(HANDOFF)]))

    code = reports.main(["write", "--plan", str(k4_path(draft_path)), "--report", "2"])

    assert code == 0
    assert capsys.readouterr().out.strip() == str(k6_path(draft_path))
    assert load_report(k6_path(draft_path).read_text(encoding="utf-8")).report_meta.report == 2
    assert not k5_path(draft_path).exists()


def test_write_all_report_2_leaves_report_1_alone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft_path = _planned(tmp_path, HANDOFF)
    report1 = k5_path(draft_path)
    report1.parent.mkdir(parents=True)
    report1.write_text("a Report 1 written before", encoding="utf-8")
    llm = PlainEchoModel()
    _use(monkeypatch, llm)

    code = reports.main(["write-all", "--analysis", ANALYSIS, "--out", str(tmp_path), "--report", "2"])

    assert code == 0
    assert len(llm.prompts) == 1 and llm.prompts[0].startswith("You write Report 2")
    assert k6_path(draft_path).exists()
    assert report1.read_text(encoding="utf-8") == "a Report 1 written before"


def test_with_an_llm_the_pipeline_writes_report_1_and_report_2_after_k4() -> None:
    config = ReportConfig(llm=None, max_attempts=3, time_format="m:ss")

    stages = pipeline_cli.report_stages(config, PlainEchoModel())

    assert [stage.name for stage in stages] == ["k2", "k4", "k5", "k6"]
    assert isinstance(stages[-2], K5Stage) and isinstance(stages[-1], K6Stage)
