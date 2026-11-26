"""The profile of Report 2: the steps with ``in_report2``, for a reader who is not technical.

Two sections: what happened (what was seen or heard, the detection and its key moment) and,
only when video and audio detected the event together, the sentence of the system that says so.
The LLM writes both. The report has no rule, no limits and no provenance: K4 marks no such step
``in_report2``, and the profile has no section for them. The key frame of the detection is shown
as a picture at the end of what happened, with a caption.
"""

from xai.contract.plan import StepType
from xai.reporting.profile import ReportProfile, SectionSpec

WHAT_HAPPENED = "What happened"
VIDEO_AND_AUDIO = "Video and audio"

REPORT2 = ReportProfile(
    number=2,
    name="report2",
    only_in_report2=True,
    sections=(
        SectionSpec(
            WHAT_HAPPENED,
            step_types=(StepType.OBSERVATION, StepType.CONCLUSION, StepType.CONTEXT),
        ),
        SectionSpec(VIDEO_AND_AUDIO, step_types=(StepType.REINFORCEMENT,)),
    ),
    cites_rule_definition=False,
    figure_section=WHAT_HAPPENED,
)
