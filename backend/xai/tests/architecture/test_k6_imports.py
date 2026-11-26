"""K6 (``xai.k6_report2``) sits on the core of the reports and names no event.

- The profile imports only the contract and the core of the reports.
- The stage may also import the paths of the pipeline; it imports no other stage.
- No module of K6 imports K2, K4, K5, the adapters, the CLI, K1 or ``sqlite3``.
- String literals of K6 name no seed event.
"""

import pytest

from xai.tests.architecture.test_imports import Module, iter_modules, violations, watchout_packages
from xai.tests.architecture.test_no_event_names import SEED_EVENTS, _code_strings
from xai.tests.support import XAI_DIR

K6_DIR = XAI_DIR / "k6_report2"
ALLOWED = {
    "xai.k6_report2.profile": {"xai.contract.plan", "xai.reporting.profile"},
    "xai.k6_report2.stage": {
        "xai.contract.model",
        "xai.pipeline.paths",
        "xai.reporting.files",
        "xai.reporting.writer",
    },
}
FORBIDDEN = (
    "xai.k2",
    "xai.k4_planner",
    "xai.k5_report1",
    "xai.adapters",
    "xai.cli",
    "xai.k1_harvester",
    "sqlite3",
)


def _modules() -> list[Module]:
    return list(iter_modules(K6_DIR, XAI_DIR.parent))


def test_k6_has_a_profile_and_a_stage() -> None:
    names = {m.name for m in _modules()}

    assert {"xai.k6_report2", "xai.k6_report2.profile", "xai.k6_report2.stage"} <= names


@pytest.mark.parametrize("module", _modules(), ids=lambda m: m.name)
def test_k6_imports_only_what_it_is_allowed_to(module: Module) -> None:
    xai_imports = {i for i in module.imports if i.split(".")[0] in ("xai", "sqlite3")}

    assert xai_imports <= ALLOWED.get(module.name, set())
    assert not [i for i in module.imports if any(i == f or i.startswith(f + ".") for f in FORBIDDEN)]


@pytest.mark.parametrize("module", _modules(), ids=lambda m: m.name)
def test_k6_respects_the_rules_of_the_architecture(module: Module) -> None:
    assert violations(module, watchout_packages()) == []


def test_k6_names_no_event_in_code() -> None:
    found = [
        f"{path.relative_to(XAI_DIR)}: {text!r}"
        for path in sorted(K6_DIR.rglob("*.py"))
        for text in _code_strings(path)
        if any(event in text for event in SEED_EVENTS)
    ]

    assert found == []
