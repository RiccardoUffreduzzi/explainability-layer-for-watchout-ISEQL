"""Report 1 and Report 2 at the end of an analysis: the pipeline on the test database.

``EchoModel`` (Report 1) and ``PlainEchoModel`` (Report 2) write one sentence per step of the
prompt, so every plan of the real analyses gets both reports; no test calls a real LLM.
"""

from pathlib import Path

import pytest

from xai.contract.plan import load_plan
from xai.contract.report import load_report
from xai.k5_report1.stage import K5Stage
from xai.k6_report2.stage import K6Stage
from xai.pipeline.paths import K4_FOLDER, K5_FOLDER, K6_FOLDER
from xai.pipeline.runner import REPORT_STAGES, PipelineRun, ReportPipeline
from xai.reporting.ports import LanguageModel, LlmUnavailable
from xai.tests import k5_support, k6_support
from xai.tests.harness import make_batch, open_reader
from xai.tests.k5_support import EchoModel, ScriptedModel
from xai.tests.k6_support import PlainEchoModel
from xai.tests.support import scene

S21 = scene(21)
S15 = scene(15)


def _run(
    watchout_db: Path, out: Path, analysis_id: str, report1: LanguageModel, report2: LanguageModel
) -> PipelineRun:
    conn, reader = open_reader(watchout_db)
    try:
        stages = (
            *REPORT_STAGES,
            K5Stage(k5_support.writer(report1)),
            K6Stage(k6_support.writer(report2)),
        )
        return ReportPipeline(make_batch(reader), stages).run(analysis_id, out)
    finally:
        conn.close()


def _reports(folder: Path) -> list[str]:
    """The JSON files of the reports (or plans) in ``folder``, as ``<event type>/<ev_id>.json``."""
    return sorted(
        p.relative_to(folder).as_posix()
        for p in folder.glob("*/*.json")
        if not p.name.endswith(".trace.json")
    )


@pytest.mark.parametrize("analysis_id", [S21, S15], ids=["condition_A", "condition_C"])
def test_the_pipeline_writes_report_1_and_report_2_for_each_plan(
    watchout_db: Path, tmp_path: Path, analysis_id: str
) -> None:
    plain = PlainEchoModel()

    run = _run(watchout_db, tmp_path, analysis_id, EchoModel(), plain)

    k4_dir, k5_dir, k6_dir = (run.folder.path / f for f in (K4_FOLDER, K5_FOLDER, K6_FOLDER))
    plans = _reports(k4_dir)
    assert plans and _reports(k5_dir) == plans == _reports(k6_dir)
    assert len(plain.prompts) == len(plans)
    for name in plans:
        plan = load_plan((k4_dir / name).read_text(encoding="utf-8"))
        report = load_report((k6_dir / name).read_text(encoding="utf-8"))
        assert (report.report_meta.report, report.report_meta.plan_hash) == (2, plan.plan_meta.plan_hash)
        rendered = {i for section in report.sections for s in section.sentences for i in s.step_ids}
        assert rendered == {s.step_id for s in plan.steps if s.in_report2}
        assert (k6_dir / name).with_suffix(".md").exists()
        assert (k6_dir / name.replace(".json", ".trace.json")).exists()


def test_report_2_is_written_when_report_1_cannot_be(watchout_db: Path, tmp_path: Path) -> None:
    unreachable = ScriptedModel([LlmUnavailable("down")] * 10)

    run = _run(watchout_db, tmp_path, S21, unreachable, PlainEchoModel())

    assert _reports(run.folder.path / K5_FOLDER) == []
    assert _reports(run.folder.path / K6_FOLDER) == _reports(run.folder.path / K4_FOLDER) != []
