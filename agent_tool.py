"""The solver as an agent tool: what the LLM sends, and what it gets back.

In an agent, the LLM never writes the schedule. It calls tools:

  1  fetch_day_data   ->  the jobs, technicians and rules for the day
  2  solve_schedule   ->  CP-SAT finds the best plan; the result says how good it is
  3  (the LLM explains the plan in plain language; a person approves)

This file holds both tool definitions, in the shape Claude's Messages API takes
(`name`, `description`, `input_schema`, `strict`), and the handlers that run
when the model calls them. Pass TOOLS as `tools=` to an agent; route each
`tool_use` block through handle_tool_call() and send back the result.

  python agent_tool.py --demo              play both calls, print what the model sees
  python agent_tool.py --demo --budget 50  faster, a slightly weaker plan

The demo needs no LLM and no API key. It plays the part of the agent harness:
it makes the calls a model would make and prints the exact JSON the model
would read back.

Needs:  pip install ortools   (only solve_schedule uses it)
"""
import argparse
import json

import check
import wgw

# ------------------------------------------------------------------ definitions
TOOLS = [
    {
        "name": "fetch_day_data",
        "description": (
            "Fetch one day's field-service work: the jobs (problem, skill needed, zone, "
            "duration, appointment window, priority, likely part), the technicians "
            "(skills, home zone, shift) and the rules every schedule must follow. "
            "Use it before planning, to see what has to be scheduled."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "scenario": {
                    "type": "string",
                    "enum": ["base", "sick"],
                    "description": "base: everyone in. sick: technician T-221 is off sick.",
                },
            },
            "required": ["scenario"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "solve_schedule",
        "description": (
            "Build the day's schedule with Google OR-Tools CP-SAT. Never write a schedule "
            "yourself; call this. It enforces every rule (each job once, skills, appointment "
            "windows, driving time, shifts, depot stops for missing parts) and optimises for: "
            "urgent jobs first, then as many jobs as possible, then the least driving and "
            "overtime. It returns the plan, the jobs left for another day, an independent "
            "rule check, and the gap: how far the plan can be, at most, from the best possible. "
            "Explain the result to the planner; don't change the plan."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "scenario": {
                    "type": "string",
                    "enum": ["base", "sick"],
                    "description": "Which day to plan; the same values as fetch_day_data.",
                },
                "search_budget": {
                    "type": "integer",
                    "description": (
                        "CP-SAT search effort in deterministic time units. 200 takes about "
                        "a minute here; smaller is faster with a weaker plan."
                    ),
                },
            },
            "required": ["scenario", "search_budget"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]

RULES = {
    "once": "each job is booked at most once",
    "skills": "the technician holds the skill the job needs",
    "windows": "the technician arrives inside the promised window",
    "overlap": "one job at a time, with driving time between jobs",
    "shifts": "leave home from 08:00; home by 18:00",
    "parts": "a 35-minute depot stop when the van lacks the likely part",
}


# ------------------------------------------------------------------ handlers
SCENARIOS = ("base", "sick")


def _scenario(scenario):
    # strict: true keeps a model to the enum, but check anyway: handlers get called other ways too
    if scenario not in SCENARIOS:
        raise ValueError(f"scenario must be one of {SCENARIOS}, got {scenario!r}")
    return scenario


def fetch_day_data(scenario):
    d = wgw.load(_scenario(scenario))
    return {
        "scenario": scenario,
        "technicians": [
            {"tech_id": t, "skills": sorted(v["skills"]), "home_zone": v["home"],
             "shift": "08:00-17:00", "max_overtime_min": v["max_ot"]}
            for t, v in sorted(d["techs"].items())
        ],
        "jobs": [
            {"job_id": j, "problem": v["problem"], "skill": v["skill"], "zone": v["zone"],
             "duration_min": v["dur"], "window": f"{wgw.hhmm(v['open'])}-{wgw.hhmm(v['close'])}",
             "priority": v["prio"], "likely_part": v["part"]}
            for j, v in sorted(d["jobs"].items())
        ],
        "rules": RULES,
    }


def solve_schedule(scenario, search_budget):
    import solve                                   # needs ortools; imported only here
    if not isinstance(search_budget, int) or not 1 <= search_budget <= 1000:
        raise ValueError(f"search_budget must be a whole number from 1 to 1000, got {search_budget!r}")
    d = wgw.load(_scenario(scenario))
    plan, info = solve.solve(d, search_budget)
    rows = [{"tech_id": t, "job_id": j, "start": s, "end": e} for t, j, s, e in plan]
    violations, stats = check.check(d, [
        {"tech": r["tech_id"], "job": r["job_id"],
         "start": wgw.mins(r["start"]), "end": wgw.mins(r["end"])} for r in rows])
    gap = (info["bound"] - info["objective"]) / max(1.0, abs(info["bound"]))
    return {
        "status": info["status"],                  # OPTIMAL, FEASIBLE or INFEASIBLE
        "gap_to_best_possible": round(gap, 4),     # 0.0014 = within 0.14% of the best plan
        "jobs_done": stats["jobs_done"],
        "jobs_total": len(d["jobs"]),
        "urgent_done": f"{stats['urgent_done']}/{stats['urgent_total']}",
        "deferred": [
            {"job_id": j, "problem": d["jobs"][j]["problem"], "priority": d["jobs"][j]["prio"]}
            for j in stats["deferred"]
        ],
        "driving_min": stats["driving_min"],
        "overtime_min": stats["overtime_min"],
        "rule_check": {r: ("pass" if not v else v) for r, v in violations.items()},
        "plan": rows,
    }


HANDLERS = {"fetch_day_data": fetch_day_data, "solve_schedule": solve_schedule}


def handle_tool_call(block):
    """One tool_use block in, one tool_result block out (Messages API shape)."""
    if block["name"] not in HANDLERS:
        return {"type": "tool_result", "tool_use_id": block["id"],
                "content": f"Unknown tool {block['name']!r}; available: {sorted(HANDLERS)}", "is_error": True}
    try:
        result = HANDLERS[block["name"]](**block["input"])
        return {"type": "tool_result", "tool_use_id": block["id"],
                "content": json.dumps(result)}
    except Exception as e:                         # report failures; don't drop them
        return {"type": "tool_result", "tool_use_id": block["id"],
                "content": f"{type(e).__name__}: {e}", "is_error": True}


# ------------------------------------------------------------------ demo
def show(title, obj, limit=None):
    print(f"\n--- {title} " + "-" * max(0, 66 - len(title)))
    text = json.dumps(obj, indent=2)
    lines = text.splitlines()
    if limit and len(lines) > limit:
        print("\n".join(lines[:limit]))
        print(f"  ... {len(lines) - limit} more lines")
    else:
        print(text)


def demo(budget, scenario):
    print("Playing the agent harness: the calls a model would make, and the JSON it would read back.")
    show("TOOLS (what the model is given)", [{"name": t["name"]} for t in TOOLS])

    call1 = {"type": "tool_use", "id": "toolu_demo_1", "name": "fetch_day_data",
             "input": {"scenario": scenario}}
    show("model -> tool_use", call1)
    res1 = handle_tool_call(call1)
    body = json.loads(res1["content"])
    show("tool_result <- fetch_day_data (abridged)", {
        "technicians": f"{len(body['technicians'])} technicians",
        "first_technician": body["technicians"][0],
        "jobs": f"{len(body['jobs'])} jobs",
        "first_job": body["jobs"][0],
        "rules": body["rules"],
    })

    call2 = {"type": "tool_use", "id": "toolu_demo_2", "name": "solve_schedule",
             "input": {"scenario": scenario, "search_budget": budget}}
    show("model -> tool_use", call2)
    print("\n(CP-SAT is searching...)")
    res2 = handle_tool_call(call2)
    if res2.get("is_error"):
        show("tool_result <- solve_schedule (error)", res2)
        return
    body = json.loads(res2["content"])
    summary = {k: v for k, v in body.items() if k != "plan"}
    summary["plan"] = body["plan"][:4] + [f"... {len(body['plan']) - 4} more rows"]
    show("tool_result <- solve_schedule (plan abridged)", summary)
    print("\nNext, the model explains this result to the planner. It doesn't edit the plan.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="play both tool calls and print the results")
    ap.add_argument("--budget", type=int, default=200, help="search_budget for solve_schedule")
    ap.add_argument("--scenario", default="base", choices=["base", "sick"])
    ap.add_argument("--print-tools", action="store_true", help="print the full tool definitions")
    a = ap.parse_args()
    if a.print_tools:
        print(json.dumps(TOOLS, indent=2))
    elif a.demo:
        demo(a.budget, a.scenario)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
