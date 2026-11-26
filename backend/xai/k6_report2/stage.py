"""the stage that ``ReportPipeline`` runs on each draft after K4, for Report 2.

It is the only module of K6 that knows where the files are. For the draft at
``<analysis_id>/<event type>/<ev_id>.json`` it reads K4's plan and K2's source of truth and
writes Report 2 in ``<analysis_id>/k6/<event type>/<ev_id>.json`` (with ``.md``, ``.trace.json``
and the key frame ``.jpg``). It reads from K4, not from K5: a failed Report 1 does not stop it.
If no report can be written it raises ``ReportFailure``.
"""

import logging
from pathlib import Path

from xai.contract.model import ContractDraft
from xai.pipeline.paths import K4_FOLDER, k2_path, k4_path, stage_path
from xai.reporting.files import write_report
from xai.reporting.writer import ReportWriter

log = logging.getLogger("xai.k6")

K6_FOLDER = "k6"


def k6_path(draft_path: Path) -> Path:
    """Where K6 writes Report 2 of the draft at ``draft_path`` (the JSON file of the report)."""
    return stage_path(draft_path, K6_FOLDER)


class K6Stage:
    """Satisfies ``xai.pipeline.runner.ReportStage``."""

    name = "k6"
    reads_from = K4_FOLDER

    def __init__(self, writer: ReportWriter, *, force: bool = False) -> None:
        if writer.profile.number != 2:
            raise ValueError(f"K6 writes Report 2, not Report {writer.profile.number}")
        self._writer = writer
        self._force = force

    def process(self, draft: ContractDraft, draft_path: Path) -> None:
        # K6 does not read the draft: the plan and the source of truth are enough.
        target = k6_path(draft_path)
        status = write_report(
            self._writer, k4_path(draft_path), k2_path(draft_path), target, force=self._force
        )
        if status == "current":
            log.info("%s is up to date: the LLM was not called", target)
