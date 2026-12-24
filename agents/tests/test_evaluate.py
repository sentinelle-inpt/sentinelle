from pathlib import Path

from sentinelle_agents.evaluate import load_cases, score
from sentinelle_agents.planner import PlanDraft, to_plan
from sentinelle_agents.samples import plan_draft

CASES = {c.id: c for c in load_cases(Path(__file__).parents[1] / "evals" / "objectives.yaml")}


def plan(reason, **changes):
    draft = {**plan_draft(), **changes}
    p = to_plan(PlanDraft.model_validate(draft))
    for s in p.suggestions:
        s.reason = reason
    return p


def test_three_objectives_per_language():
    languages = [c.language for c in CASES.values()]
    assert {x: languages.count(x) for x in languages} == {"fr": 3, "en": 3, "ar": 3}


def test_a_good_plan_passes_every_check():
    checks = score(CASES["fr-laptops"], plan("Cette boutique est citée dans les objectifs et vend des ordinateurs"))
    assert [k for k, ok in checks.items() if not ok] == []
    assert "history warning" in checks and "price" in checks


def test_a_poor_plan_fails_the_right_checks():
    checks = score(CASES["ar-flights"], plan("The shop is named in the objective", competitors=[], warnings=[], kpis=[]))
    failed = {k for k, ok in checks.items() if not ok}
    assert failed == {"countries", "competitors", "figures", "language", "named"}
