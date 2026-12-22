"""Stage 1: cards in "To plan" get done checks and a plan from a read-only agent, then wait in "Needs you"."""
import json
import pathlib
import subprocess

PROMPT = (pathlib.Path(__file__).parent / "planner.md").read_text()

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "done_checks": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "claim": {"type": "string"},
                "checked_by": {"enum": ["test", "command", "human", "client"]},
            },
            "required": ["claim", "checked_by"],
        }},
        "plan": {"type": "array", "items": {"type": "string"}},
        "questions": {"type": "array", "items": {"type": "string"}},
        "size": {"enum": ["small", "medium", "large"]},
    },
    "required": ["summary", "done_checks", "plan", "questions", "size"],
}

# The planner may only read. Anything else is refused without asking (dontAsk).
READ_ONLY_TOOLS = "Read Grep Glob Bash(git log:*) Bash(git show:*) Bash(git diff:*) Bash(ls:*)"


def run_claude(prompt, project_dir, model, max_budget_usd):
    cmd = [
        "claude", "-p", prompt,
        "--append-system-prompt", PROMPT,
        "--output-format", "json",
        "--json-schema", json.dumps(PLAN_SCHEMA),
        "--permission-mode", "dontAsk",
        "--allowedTools", READ_ONLY_TOOLS,
        "--max-budget-usd", str(max_budget_usd),
        "--no-session-persistence",
    ]
    if model:
        cmd += ["--model", model]
    out = subprocess.run(cmd, cwd=project_dir, capture_output=True, text=True, timeout=1800)
    try:
        result = json.loads(out.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"claude exited {out.returncode}: {(out.stderr or out.stdout)[-500:]}") from None
    if result.get("is_error") or not result.get("structured_output"):
        raise RuntimeError(f"planner failed: {result.get('subtype')} {str(result.get('errors') or '')[:300]}")
    return result["structured_output"], result.get("total_cost_usd")


def format_plan(plan, cost):
    lines = ["**Proposed by the planning agent — please check before anything is built.**", "",
             plan["summary"], "", f"**Size:** {plan['size']}", "", "**Plan:**"]
    lines += [f"{i}. {step}" for i, step in enumerate(plan["plan"], 1)]
    if plan["questions"]:
        lines += ["", "**Questions:**"] + [f"- {q}" for q in plan["questions"]]
    lines += ["", "The done checks are in the checklist on this card. Edit them freely, then move the card "
              "to the next list when you agree."]
    if cost is not None:
        lines += ["", f"_planning cost: ${cost:.2f}_"]
    return "\n".join(lines)


def plan_card(tracker, card, project_dir, model=None, max_budget_usd=2.0, claude=run_claude):
    tracker.set_state(card["id"], "planning")   # claim it first, so no other run picks it up
    prompt = f"Task card: {card['title']}\n\n{card['description'] or '(no description)'}"
    try:
        plan, cost = claude(prompt, project_dir, model, max_budget_usd)
    except Exception as e:
        tracker.comment(card["id"], f"**Planning failed:** {e}\n\nMove the card back to the planning list to retry.")
        tracker.set_state(card["id"], "needs_you")
        return False
    tracker.add_checklist(card["id"], "Done checks",
                          [f"[{c['checked_by']}] {c['claim']}" for c in plan["done_checks"]])
    tracker.comment(card["id"], format_plan(plan, cost))
    tracker.set_state(card["id"], "needs_you")
    return True


def plan_all(tracker, project_dir, **options):
    cards = tracker.tasks_in("to_plan")
    for card in cards:
        ok = plan_card(tracker, card, project_dir, **options)
        print(f"{'planned' if ok else 'FAILED '}  {card['title']}  {card['url']}")
    return len(cards)
