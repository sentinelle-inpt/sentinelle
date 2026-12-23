"""Score a real model as Planner. It calls the model and spends money: run it by hand, never in CI.

    python scripts/evaluate_planner.py anthropic                 # needs ANTHROPIC_API_KEY
    python scripts/evaluate_planner.py ollama/<model>            # needs Ollama running
    python scripts/evaluate_planner.py anthropic --only fr-laptops --max-usd 0.5

Writes docs/evaluations/planner-<model>.md. Stops at --max-usd (default 3).
"""
import argparse
import re
import sys
import time
from datetime import date
from pathlib import Path

from sentinelle_agents import PLANNER, AgentError, Toolbox, run_agent
from sentinelle_agents.evaluate import load_cases, score
from sentinelle_contracts import ProjectPlan
from sentinelle_llm import BudgetExceeded, Gateway, LLMDisabled, LLMError, LLMSettings

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model", help="anthropic, openai/<model>, azure/<deployment> or ollama/<model>")
    ap.add_argument("--only", nargs="*", help="ids from agents/evals/objectives.yaml")
    ap.add_argument("--max-usd", type=float, default=3.0)
    args = ap.parse_args()
    cases = [c for c in load_cases(ROOT / "agents/evals/objectives.yaml") if not args.only or c.id in args.only]
    settings = LLMSettings(default=args.model, plan="", monthly_budget_usd=args.max_usd)
    provider, model = settings.model_for("plan")
    llm, rows, passed, total, spent = Gateway(settings), [], 0, 0, 0.0
    for case in cases:
        started = time.monotonic()
        box = Toolbox(PLANNER, {}, llm, lambda *_: None, args.max_usd)
        try:
            out = run_agent(PLANNER, {"objective": case.objective, "language": case.language}, box)
            if out.status != "done":
                raise AgentError(out.error)
            checks = score(case, ProjectPlan.model_validate(out.state["plan"]))
            failed = [k for k, ok in checks.items() if not ok]
        except (BudgetExceeded, LLMDisabled) as e:
            print(f"Stopped: {e}")
            return 1
        except (AgentError, LLMError) as e:
            checks, failed = {"answer": False}, [f"no plan: {e}"]
        passed, total, spent = passed + sum(checks.values()), total + len(checks), spent + box.cost
        rows.append(f"| {case.id} | {sum(checks.values())}/{len(checks)} | {', '.join(failed) or 'none'} | "
                    f"{time.monotonic() - started:.0f} s | ${box.cost:.3f} |")
        print(rows[-1])
    if not total:
        print("No objective selected.")
        return 1
    print(f"{provider}/{model}: {passed}/{total} checks ({passed / total:.0%}), ${spent:.2f}")
    if args.only:
        return 0                                                    # a partial run is not a published score
    target = ROOT / "docs/evaluations" / f"planner-{re.sub(r'[^a-z0-9.]+', '-', f'{provider}-{model}'.lower())}.md"
    target.parent.mkdir(exist_ok=True)
    target.write_text("\n".join([
        f"# Planner: {provider}/{model}", "",
        f"{date.today().isoformat()} · **{passed}/{total} checks passed ({passed / total:.0%})** · ${spent:.2f}", "",
        "| Objective | Score | Failed checks | Time | Cost |", "|---|---|---|---|---|", *rows, ""]), encoding="utf-8")
    print(f"Written: {target.relative_to(ROOT)}. Add it to mkdocs.yml.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
