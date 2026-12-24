import pytest

from sentinelle_llm.grounding import ground, numbers
from sentinelle_llm.types import Passage, Segment

P = [Passage("a", "The 2027 budget is 1 299,00 MAD."), Passage("b", "Delivery takes 5 days.")]


def test_figures_are_compared_whatever_their_format():
    assert numbers("1 299,00") == numbers("1,299.00") == numbers("1299") == {"1299"}
    assert numbers("12.5") != numbers("125.5")


@pytest.mark.parametrize("segments, text, dropped", [
    ([Segment("In short, "), Segment("the budget is 1299 MAD.", ("a",))], "In short, the budget is 1299 MAD.", 0),
    ([Segment("The budget is 1399 MAD.", ("a",)), Segment("It takes 5 days.", ("b",))], "It takes 5 days.", 1),     # wrong figure
    ([Segment("The budget is 1299 MAD.", ("b",))], "", 1),                                                             # wrong source
    ([Segment("Competitors will certainly follow this decision within the next year or so.")], "", 1),                 # no source
    ([Segment("The budget is 1299 MAD.", ("zz",))], "", 1),                                                            # invented source
    ([Segment("NOT_FOUND")], "", 0), ([Segment("Hello.")], "", 0)])
def test_only_supported_statements_remain(segments, text, dropped):
    g = ground(segments, P)
    assert "".join(s.text for s in g.segments) == text and g.dropped == dropped and g.found == bool(text)
