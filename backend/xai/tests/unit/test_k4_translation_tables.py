"""The closed tables of the translation: a new kind, operator or modality shows up here."""

from typing import get_args

import pytest

from xai.adapters.resource_files import load_glossary
from xai.contract.model import ConstraintNode, SelectionNode
from xai.k4_planner.readings import INFINITE, reading_condition
from xai.k4_planner.rules import RULES
from xai.k4_planner.rules.selection import TERM_KIND


def _kinds() -> set[str]:
    nodes = get_args(get_args(ConstraintNode)[0])
    return {kind for node in nodes for kind in get_args(node.model_fields["kind"].annotation)}


def test_every_kind_but_the_set_operation_has_a_rule() -> None:
    assert set(RULES) == _kinds() - {"set_operation"}


def test_a_selection_node_has_a_glossary_kind_for_each_modality() -> None:
    modalities = set(get_args(SelectionNode.model_fields["modality"].annotation)) - {"mixed"}

    assert set(TERM_KIND) == modalities


@pytest.mark.parametrize("operator", sorted(load_glossary().operators))
def test_every_reading_of_the_glossary_is_one_k4_can_choose(operator: str) -> None:
    conditions = [r.condition for r in load_glossary().operators[operator].parameter_readings]
    choosable = {reading_condition(param, value) for param in ("δ", "ε") for value in (INFINITE, 1)}

    assert conditions
    assert set(conditions) <= choosable
